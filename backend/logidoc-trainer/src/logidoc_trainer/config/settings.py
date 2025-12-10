"""
Configuration settings for LogiDoc Trainer.
"""

from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings


class DatabaseConfig(BaseModel):
    """Database connection configuration."""
    
    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    database: str = Field(default="logidoc_trainer", description="Database name")
    username: str = Field(..., description="Database username")
    password: str = Field(..., description="Database password")
    
    @property
    def url(self) -> str:
        """Generate database URL for SQLAlchemy."""
        return f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"


class ChatGPTConfig(BaseModel):
    """ChatGPT API configuration."""
    
    api_key: str = Field(..., description="OpenAI API key")
    model: str = Field(default="gpt-4o", description="ChatGPT model to use")
    temperature: float = Field(default=0.0, ge=0.0, le=2.0, description="Model temperature")
    max_tokens: int = Field(default=4096, ge=1, le=16384, description="Maximum tokens per request")
    timeout: int = Field(default=60, ge=1, description="API request timeout in seconds")
    max_retries: int = Field(default=3, ge=0, description="Maximum number of retries for failed requests")


class TrainerConfig(BaseModel):
    """Training process configuration."""
    
    input_directory: Path = Field(..., description="Directory containing documents to process")
    batch_size: int = Field(default=10, ge=1, le=100, description="Number of files to process in batch")
    log_level: str = Field(default="INFO", description="Logging level")
    dry_run: bool = Field(default=False, description="Run without making database changes")
    resume_from: Optional[str] = Field(default=None, description="Resume processing from specific file")
    supported_formats: List[str] = Field(
        default=[".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".txt", ".docx", ".doc", ".xlsx", ".xls"],
        description="Supported document formats"
    )
    max_file_size_mb: int = Field(default=50, ge=1, description="Maximum file size in MB")
    
    @validator('input_directory')
    def validate_input_directory(cls, v):
        """Validate that input directory exists and is readable."""
        if not v.exists():
            raise ValueError(f"Input directory does not exist: {v}")
        if not v.is_dir():
            raise ValueError(f"Input path is not a directory: {v}")
        return v
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level: {v}. Must be one of {valid_levels}")
        return v.upper()


class AppConfig(BaseSettings):
    """Main application configuration."""
    
    database: DatabaseConfig
    chatgpt: ChatGPTConfig
    trainer: TrainerConfig
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        env_nested_delimiter = "__"
        case_sensitive = False
    
    @classmethod
    def from_env_file(cls, env_file: Optional[Path] = None) -> "AppConfig":
        """Load configuration from environment file."""
        if env_file and env_file.exists():
            return cls(_env_file=env_file)
        return cls()
    
    def validate_config(self) -> None:
        """Validate the entire configuration."""
        # Additional cross-field validation can be added here
        if self.trainer.batch_size > 50 and self.chatgpt.max_retries < 2:
            raise ValueError("Large batch sizes should have higher retry counts")


def load_config(config_file: Optional[Path] = None) -> AppConfig:
    """
    Load application configuration from environment variables and optional config file.
    
    Args:
        config_file: Optional path to configuration file
        
    Returns:
        Loaded and validated configuration
        
    Raises:
        ValueError: If configuration is invalid
    """
    try:
        config = AppConfig.from_env_file(config_file)
        config.validate_config()
        return config
    except Exception as e:
        raise ValueError(f"Failed to load configuration: {e}")
