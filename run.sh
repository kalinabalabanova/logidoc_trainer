#!/bin/bash

# LogiDoc Trainer - Run Script
# This script provides convenient commands to run the LogiDoc Trainer service

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Default configuration
ENV_FILE=".env"
PYTHON_CMD="python3"
VENV_DIR="venv"

# Function to print colored output
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if virtual environment exists
check_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        print_warning "Virtual environment not found. Creating one..."
        python3 -m venv "$VENV_DIR"
        print_success "Virtual environment created at $VENV_DIR"
    fi
}

# Function to activate virtual environment
activate_venv() {
    if [ -f "$VENV_DIR/bin/activate" ]; then
        source "$VENV_DIR/bin/activate"
        print_info "Virtual environment activated"
    elif [ -f "$VENV_DIR/Scripts/activate" ]; then
        source "$VENV_DIR/Scripts/activate"
        print_info "Virtual environment activated (Windows)"
    else
        print_error "Cannot find virtual environment activation script"
        exit 1
    fi
}

# Function to install dependencies
install_deps() {
    print_info "Installing dependencies..."
    pip install -r requirements.txt
    print_success "Dependencies installed"
}

# Function to check configuration
check_config() {
    if [ ! -f "$ENV_FILE" ]; then
        if [ -f ".env.example" ]; then
            print_warning "No .env file found. Copying from .env.example..."
            cp .env.example .env
            print_warning "Please edit .env file with your actual configuration"
        else
            print_error "No configuration file found. Please create .env file"
            exit 1
        fi
    fi
    
    print_info "Checking configuration..."
    $PYTHON_CMD src/main.py check-config --config "$ENV_FILE"
}

# Function to check database connectivity
check_database() {
    print_info "Checking database connectivity..."
    $PYTHON_CMD src/main.py check-database --config "$ENV_FILE"
}

# Function to check API connectivity
check_api() {
    print_info "Checking ChatGPT API connectivity..."
    $PYTHON_CMD src/main.py check-api --config "$ENV_FILE"
}

# Function to check system dependencies
check_system_deps() {
    print_info "Checking system dependencies..."
    
    # Check for poppler-utils
    if command -v pdftoppm >/dev/null 2>&1; then
        print_success "Poppler is installed and available"
    else
        print_error "Poppler not found in PATH"
        print_info "Install instructions:"
        print_info "  macOS: brew install poppler"
        print_info "  Ubuntu/Debian: sudo apt-get install poppler-utils"
        print_info "  CentOS/RHEL: sudo yum install poppler-utils"
        return 1
    fi
    
    return 0
}

# Function to run health checks
health_check() {
    print_info "Running health checks..."
    check_config
    check_database
    check_api
    check_system_deps
    print_success "All health checks passed!"
}

# Function to run training
run_training() {
    local input_dir="$1"
    local extra_args="${@:2}"
    
    if [ -z "$input_dir" ]; then
        print_error "Input directory is required"
        echo "Usage: $0 train <input_directory> [additional_options]"
        exit 1
    fi
    
    if [ ! -d "$input_dir" ]; then
        print_error "Input directory does not exist: $input_dir"
        exit 1
    fi
    
    print_info "Starting document training..."
    print_info "Input directory: $input_dir"
    print_info "Additional options: $extra_args"
    
    $PYTHON_CMD src/main.py train "$input_dir" --config "$ENV_FILE" $extra_args
}

# Function to run dry training
run_dry_training() {
    local input_dir="$1"
    local extra_args="${@:2}"
    
    print_info "Running dry training (no database changes)..."
    run_training "$input_dir" --dry-run --verbose $extra_args
}

# Function to reset database to base values
reset_database() {
    local backend_dir="$SCRIPT_DIR/backend/logidoc-trainer"
    local sql_file="$backend_dir/reset_database.sql"
    
    if [ ! -f "$sql_file" ]; then
        print_error "Reset SQL file not found: $sql_file"
        exit 1
    fi
    
    echo ""
    echo "============================================================"
    echo "LogiDoc Trainer - Database Reset"
    echo "============================================================"
    echo "This will DROP all tables and recreate with base values only."
    echo "All training data will be LOST!"
    echo "============================================================"
    echo ""
    
    read -p "Are you sure you want to reset the database? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        print_info "Database reset cancelled."
        exit 0
    fi
    
    print_info "Resetting database..."
    
    # Load .env for database connection
    if [ -f "$backend_dir/.env" ]; then
        source "$backend_dir/.env"
    fi
    
    # Extract database connection from .env
    DB_HOST="${DATABASE__HOST:-localhost}"
    DB_PORT="${DATABASE__PORT:-5432}"
    DB_NAME="${DATABASE__DATABASE:-logidoc_trainer}"
    DB_USER="${DATABASE__USERNAME:-app}"
    
    print_info "Connecting to: $DB_HOST:$DB_PORT/$DB_NAME as $DB_USER"
    
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f "$sql_file"
    
    if [ $? -eq 0 ]; then
        print_success "Database reset complete!"
    else
        print_error "Database reset failed!"
        exit 1
    fi
}

# Function to process HRA folder - runs training on all files
process_hra_folder() {
    local backend_dir="$SCRIPT_DIR/backend/logidoc-trainer"
    local hra_dir="$SCRIPT_DIR/HRA"
    local max_files="${1:-0}"  # 0 means all files
    
    if [ ! -d "$hra_dir" ]; then
        print_error "HRA directory not found: $hra_dir"
        exit 1
    fi
    
    echo ""
    echo "============================================================"
    echo "LogiDoc Trainer - HRA Folder Processing"
    echo "============================================================"
    echo "Started: $(date)"
    echo "HRA directory: $hra_dir"
    if [ "$max_files" -gt 0 ]; then
        echo "Max files: $max_files"
    else
        echo "Max files: ALL"
    fi
    echo "============================================================"
    echo ""
    
    # Change to backend directory and use its venv
    cd "$backend_dir"
    source venv/bin/activate
    
    # Run the training script with run_training.py
    if [ "$max_files" -gt 0 ]; then
        python run_training.py "$max_files"
    else
        python run_training.py
    fi
}

# Function to show usage
show_usage() {
    echo "LogiDoc Trainer - Run Script"
    echo ""
    echo "Usage: $0 <command> [options]"
    echo ""
    echo "Commands:"
    echo "  setup                           - Set up virtual environment and install dependencies"
    echo "  check-config                    - Check configuration validity"
    echo "  check-database                  - Check database connectivity"
    echo "  check-api                       - Check ChatGPT API connectivity"
    echo "  check-system                    - Check system dependencies (poppler)"
    echo "  health                          - Run all health checks"
    echo "  train <dir> [options]           - Run training on directory"
    echo "  dry-run <dir> [options]         - Run dry training (no database changes)"
    echo "  process-hra [N]                 - Process HRA folder (N = max files, omit for all)"
    echo "  reset-db                        - Reset database to base values only"
    echo "  interactive                     - Interactive mode with menu"
    echo ""
    echo "Training Options:"
    echo "  --batch-size N                  - Set batch size (default: 10)"
    echo "  --verbose                       - Enable verbose logging"
    echo "  --resume-from FILE              - Resume from specific file"
    echo "  --log-level LEVEL               - Set log level (DEBUG, INFO, WARNING, ERROR)"
    echo ""
    echo "Examples:"
    echo "  $0 setup"
    echo "  $0 health"
    echo "  $0 process-hra              # Process all files in HRA folder"
    echo "  $0 process-hra 10           # Process first 10 files in HRA folder"
    echo "  $0 train /path/to/documents"
    echo "  $0 train /path/to/documents --batch-size 5 --verbose"
    echo "  $0 dry-run /path/to/documents"
}

# Function for interactive mode
interactive_mode() {
    while true; do
        echo ""
        echo "=== LogiDoc Trainer - Interactive Mode ==="
        echo "1. Setup environment"
        echo "2. Run health checks"
        echo "3. Train on documents"
        echo "4. Dry run training"
        echo "5. Check configuration"
        echo "6. Check database"
        echo "7. Check API"
        echo "8. Exit"
        echo ""
        read -p "Select option (1-8): " choice
        
        case $choice in
            1)
                setup_environment
                ;;
            2)
                health_check
                ;;
            3)
                read -p "Enter input directory: " input_dir
                read -p "Enter additional options (optional): " extra_args
                run_training "$input_dir" $extra_args
                ;;
            4)
                read -p "Enter input directory: " input_dir
                read -p "Enter additional options (optional): " extra_args
                run_dry_training "$input_dir" $extra_args
                ;;
            5)
                check_config
                ;;
            6)
                check_database
                ;;
            7)
                check_api
                ;;
            8)
                print_info "Goodbye!"
                exit 0
                ;;
            *)
                print_error "Invalid option. Please select 1-8."
                ;;
        esac
    done
}

# Function to set up environment
setup_environment() {
    print_info "Setting up LogiDoc Trainer environment..."
    
    # Check and create virtual environment
    check_venv
    
    # Activate virtual environment
    activate_venv
    
    # Install dependencies
    install_deps
    
    # Check configuration
    check_config
    
    print_success "Environment setup completed!"
    print_info "You can now run: $0 health"
}

# Main script logic
main() {
    case "${1:-}" in
        "setup")
            setup_environment
            ;;
        "check-config")
            check_venv
            activate_venv
            check_config
            ;;
        "check-database")
            check_venv
            activate_venv
            check_database
            ;;
        "check-api")
            check_venv
            activate_venv
            check_api
            ;;
        "check-system")
            check_system_deps
            ;;
        "health")
            check_venv
            activate_venv
            health_check
            ;;
        "train")
            check_venv
            activate_venv
            shift
            run_training "$@"
            ;;
        "dry-run")
            check_venv
            activate_venv
            shift
            run_dry_training "$@"
            ;;
        "process-hra")
            shift
            process_hra_folder "$@"
            ;;
        "reset-db")
            reset_database
            ;;
        "interactive")
            check_venv
            activate_venv
            interactive_mode
            ;;
        "help"|"--help"|"-h")
            show_usage
            ;;
        "")
            show_usage
            ;;
        *)
            print_error "Unknown command: $1"
            echo ""
            show_usage
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"
