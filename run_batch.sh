#!/bin/bash

# Console Batch Document Processor Runner
# Processes all files in HRA folder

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

print_info "Starting Console Batch Document Processor"
print_info "Processing all files in HRA folder..."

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
echo "# Console Batch Document Processor Log" > "$LOGS_FILE"
echo "# Started: $(date)" >> "$LOGS_FILE"
echo "# Processing: HRA folder recursively with PDF conversion" >> "$LOGS_FILE"
echo "# Features: Auto PDF conversion, page counting, detailed logging" >> "$LOGS_FILE"
echo "# =============================================" >> "$LOGS_FILE"
echo "" >> "$LOGS_FILE"

print_success "Log file cleaned and initialized: $LOGS_FILE"

# Run the batch processor
print_info "Running batch document processor..."
print_info "This will process ALL files in the HRA folder"
print_info "Check $LOGS_FILE for detailed progress logs"

python src/console_batch_processor.py

print_success "Batch processing completed! Check $LOGS_FILE for detailed logs."
