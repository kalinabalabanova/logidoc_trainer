"""
Main CLI application for LogiDoc Trainer.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import click

from ..config.settings import load_config, TrainerConfig, DatabaseConfig, ChatGPTConfig
from ..config.logging import configure_logging, get_logger
from ..database.connection import initialize_database
from ..services.trainer import DocumentTrainer


@click.command()
@click.argument('input_directory', type=click.Path(exists=True, file_okay=False, dir_okay=True, path_type=Path))
@click.option(
    '--config', '-c', 
    type=click.Path(exists=True, path_type=Path), 
    help='Configuration file path (.env file)'
)
@click.option(
    '--dry-run', 
    is_flag=True, 
    help='Run without making database changes'
)
@click.option(
    '--verbose', '-v', 
    is_flag=True, 
    help='Enable verbose logging'
)
@click.option(
    '--resume-from', 
    type=str, 
    help='Resume processing from specific file'
)
@click.option(
    '--batch-size', 
    type=int, 
    default=1, 
    help='Batch size (currently unused - processing is sequential)'
)
@click.option(
    '--log-level',
    type=click.Choice(['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], case_sensitive=False),
    default='INFO',
    help='Set logging level'
)
def train(
    input_directory: Path,
    config: Optional[Path],
    dry_run: bool,
    verbose: bool,
    resume_from: Optional[str],
    batch_size: int,
    log_level: str
) -> None:
    """
    Train LogiDoc by analyzing documents in INPUT_DIRECTORY.
    
    This command processes documents recursively in the specified directory,
    uses ChatGPT to identify document types and extract fields, then stores
    the results in the database for building a knowledge base.
    
    Example usage:
    
        logidoc-trainer /path/to/documents --config .env --verbose
        
        logidoc-trainer /path/to/documents --dry-run --batch-size 5
        
        logidoc-trainer /path/to/documents --resume-from "document.pdf"
    """
    
    # Configure logging
    if verbose:
        log_level = 'DEBUG'
    
    configure_logging(log_level=log_level)
    logger = get_logger(__name__)
    
    logger.info("LogiDoc Trainer starting", 
                input_directory=str(input_directory),
                dry_run=dry_run,
                batch_size=batch_size,
                resume_from=resume_from)
    
    try:
        # Load configuration
        app_config = load_config(config)
        
        # Override trainer config with CLI arguments
        trainer_config = TrainerConfig(
            input_directory=input_directory,
            batch_size=batch_size,
            log_level=log_level,
            dry_run=dry_run,
            resume_from=resume_from,
            supported_formats=app_config.trainer.supported_formats,
            max_file_size_mb=app_config.trainer.max_file_size_mb
        )
        
        # Update app config with CLI overrides
        app_config.trainer = trainer_config
        
        logger.info("Configuration loaded successfully")
        
        # Run the training process
        asyncio.run(run_training(app_config))
        
    except Exception as e:
        logger.error("Training failed", error=str(e))
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


async def run_training(app_config) -> None:
    """
    Run the document training process.
    
    Args:
        app_config: Application configuration
    """
    logger = get_logger(__name__)
    
    try:
        # Initialize database
        if not app_config.trainer.dry_run:
            db_manager = initialize_database(app_config.database)
            
            # Test database connection
            if not await db_manager.health_check():
                raise RuntimeError("Database connection failed")
            
            logger.info("Database connection established")
        else:
            logger.info("Dry run mode: database operations will be simulated")
        
        # Initialize document trainer
        trainer = DocumentTrainer(
            chatgpt_config=app_config.chatgpt,
            trainer_config=app_config.trainer
        )
        
        # Run training process
        await trainer.train_from_directory()
        
        logger.info("Training completed successfully")
        
    except KeyboardInterrupt:
        logger.warning("Training interrupted by user")
        raise
    except Exception as e:
        logger.error("Training process failed", error=str(e))
        raise
    finally:
        # Cleanup database connections
        if not app_config.trainer.dry_run:
            try:
                from ..database.connection import get_database_manager
                db_manager = get_database_manager()
                await db_manager.close()
                logger.info("Database connections closed")
            except Exception as e:
                logger.warning("Error closing database connections", error=str(e))


@click.group()
def cli():
    """LogiDoc Trainer - Document Analysis and Field Extraction Service."""
    pass


@cli.command()
@click.option('--config', '-c', type=click.Path(path_type=Path), help='Configuration file path')
def check_config(config: Optional[Path]) -> None:
    """Check configuration validity."""
    try:
        app_config = load_config(config)
        click.echo("✅ Configuration is valid")
        click.echo(f"Database: {app_config.database.host}:{app_config.database.port}/{app_config.database.database}")
        click.echo(f"ChatGPT Model: {app_config.chatgpt.model}")
        click.echo(f"Supported Formats: {', '.join(app_config.trainer.supported_formats)}")
    except Exception as e:
        click.echo(f"❌ Configuration error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(path_type=Path), help='Configuration file path')
def check_database(config: Optional[Path]) -> None:
    """Check database connectivity."""
    async def _check_db():
        try:
            app_config = load_config(config)
            db_manager = initialize_database(app_config.database)
            
            if await db_manager.health_check():
                click.echo("✅ Database connection successful")
                
                # Check if required tables exist
                if await db_manager.check_tables_exist():
                    click.echo("✅ All required tables exist")
                else:
                    click.echo("❌ Required tables missing in database", err=True)
                    click.echo("Please ensure the database schema has been created", err=True)
                    sys.exit(1)
            else:
                click.echo("❌ Database connection failed", err=True)
                sys.exit(1)
                
        except Exception as e:
            click.echo(f"❌ Database error: {e}", err=True)
            sys.exit(1)
        finally:
            try:
                await db_manager.close()
            except:
                pass
    
    asyncio.run(_check_db())


@cli.command()
@click.option('--config', '-c', type=click.Path(path_type=Path), help='Configuration file path')
def check_api(config: Optional[Path]) -> None:
    """Check ChatGPT API connectivity."""
    async def _check_api():
        try:
            from ..services.chatgpt_client import ChatGPTClient
            
            app_config = load_config(config)
            client = ChatGPTClient(app_config.chatgpt)
            
            # Test with a simple request
            test_content = b"This is a test document."
            response = await client.classify_document_type(test_content, "test.txt")
            
            if response.success:
                click.echo("✅ ChatGPT API connection successful")
                click.echo(f"Tokens used: {response.tokens_used}")
            else:
                click.echo(f"❌ ChatGPT API test failed: {response.error}", err=True)
                sys.exit(1)
                
        except Exception as e:
            click.echo(f"❌ API error: {e}", err=True)
            sys.exit(1)
    
    asyncio.run(_check_api())


# Add the train command to the CLI group
cli.add_command(train)


def main():
    """Entry point for the CLI application."""
    cli()


if __name__ == '__main__':
    main()
