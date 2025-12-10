#!/usr/bin/env python
"""
Run the LogiDoc Trainer with logging to file.
"""

import sys
sys.path.insert(0, 'src')

import asyncio
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

from logidoc_trainer.config.settings import load_config
from logidoc_trainer.services.trainer import DocumentTrainer
from logidoc_trainer.services.processing_logger import FileProcessingLogger
from logidoc_trainer.database.connection import initialize_database


async def run_training(max_files: int = None):
    """Run the training process."""
    config = load_config()
    
    # Set up log file
    log_file = 'training_log.txt'
    FileProcessingLogger.set_log_file(log_file)
    print(f"Logging to: {log_file}")
    
    try:
        # Print database connection info
        print("\n" + "="*60)
        print("DATABASE CONNECTION")
        print("="*60)
        print(f"  Host: {config.database.host}")
        print(f"  Port: {config.database.port}")
        print(f"  Database: {config.database.database}")
        print(f"  Username: {config.database.username}")
        print("="*60 + "\n")
        
        # Initialize database connection
        print('Initializing database connection...')
        db_manager = initialize_database(config.database)
        health = await db_manager.health_check()
        print(f'Database health: {health}')
        
        # Not dry run - actually process and store
        config.trainer.dry_run = False
        
        trainer = DocumentTrainer(config.chatgpt, config.trainer)
        
        # Discover files
        files = list(await trainer._discover_files())
        
        if max_files:
            files = files[:max_files]
        
        print(f'\nWill process {len(files)} files')
        
        # Process them
        await trainer._process_files_sequentially(files)
        
        # Print database summary
        print("\n" + "="*60)
        print("DATABASE SUMMARY")
        print("="*60)
        
        async with db_manager.get_session() as session:
            from sqlalchemy import text
            
            # Count documents
            result = await session.execute(text("SELECT COUNT(*) FROM document"))
            doc_count = result.scalar()
            print(f"Total documents: {doc_count}")
            
            # Count templates
            result = await session.execute(text("SELECT COUNT(*) FROM document_template"))
            template_count = result.scalar()
            print(f"Total templates: {template_count}")
            
            # List templates
            result = await session.execute(text(
                "SELECT document_type, COUNT(d.document_id) as doc_count "
                "FROM document_template t "
                "LEFT JOIN document d ON t.template_id = d.template_id "
                "GROUP BY t.document_type ORDER BY doc_count DESC"
            ))
            print("\nDocuments by type:")
            for row in result:
                print(f"  - {row[0]}: {row[1]} documents")
            
            # Custom field frequency (per document type)
            result = await session.execute(text(
                "SELECT field_name, document_type, occurrence_count "
                "FROM custom_field_frequency "
                "ORDER BY occurrence_count DESC LIMIT 10"
            ))
            print("\nTop custom fields (promotion candidates):")
            for row in result:
                print(f"  - {row[0]} ({row[1]}): {row[2]} occurrences")
        
        return trainer.stats
        
    finally:
        FileProcessingLogger.close_log_file()
        print(f"\nLog saved to: {log_file}")


if __name__ == "__main__":
    # Process all files if no argument, or limit to N files if argument provided
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "0" or arg.lower() == "all":
            max_files = None  # Process all
            print("Starting training with ALL files...")
        else:
            max_files = int(arg)
            print(f"Starting training with max {max_files} files...")
    else:
        max_files = None  # Process all by default
        print("Starting training with ALL files...")
    
    stats = asyncio.run(run_training(max_files))
    
    print(f"\n=== FINAL STATS ===")
    print(f"  Processed: {stats.processed_files}")
    print(f"  Failed: {stats.failed_files}")
    print(f"  Documents stored: {stats.documents_stored}")
    print(f"  Tokens used: {stats.total_tokens_used}")
