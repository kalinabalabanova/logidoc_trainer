#!/bin/bash

# Console Document Processor Runner
# Usage: ./run_console.sh <file_path>

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print colored output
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

# Check if file path is provided
if [ $# -eq 0 ]; then
    print_error "No file path provided"
    echo "Usage: $0 <file_path>"
    echo "Example: $0 /path/to/document.pdf"
    exit 1
fi

FILE_PATH="$1"

# Check if file exists
if [ ! -f "$FILE_PATH" ]; then
    print_error "File not found: $FILE_PATH"
    exit 1
fi

print_info "Starting Console Document Processor"
print_info "File: $FILE_PATH"

# Activate virtual environment
if [ -d "venv" ]; then
    print_info "Activating virtual environment"
    source venv/bin/activate
else
    print_warning "Virtual environment not found, using system Python"
fi

# Set environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"

# Clear previous logs
LOGS_FILE="../../../logs.txt"
print_info "Cleaning previous logs..."
echo "# Console Document Processor Log" > "$LOGS_FILE"
echo "# Started: $(date)" >> "$LOGS_FILE"
echo "# File: $FILE_PATH" >> "$LOGS_FILE"
echo "# Features: Auto PDF conversion, page counting, detailed logging" >> "$LOGS_FILE"
echo "# =============================================" >> "$LOGS_FILE"
echo "" >> "$LOGS_FILE"

print_success "Log file cleaned and initialized: $LOGS_FILE"

# Run the console processor
print_info "Running document processor..."
python src/console_processor.py "$FILE_PATH"

print_success "Processing completed! Check $LOGS_FILE for detailed logs."
