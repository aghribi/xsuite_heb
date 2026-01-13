#!/bin/bash
# ============================================================================
# Array Job Management Script
# ============================================================================
#
# Helper script for managing FCCee array job submissions
#
# Usage:
#   ./manage_array_jobs.sh [command]
#
# Commands:
#   generate  - Generate parameter combinations CSV
#   preview   - Preview parameter combinations
#   submit    - Submit array job
#   status    - Check status of running array jobs
#   cancel    - Cancel all array jobs
#   clean     - Clean up old log files
#   help      - Show this help message
#
# ============================================================================

PARAM_FILE="parameter_combinations.csv"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored messages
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

# Function: Generate parameter combinations
generate_params() {
    print_info "Generating parameter combinations..."

    source $(conda info --base)/etc/profile.d/conda.sh
    conda activate "$ENV_PATH"

    python generate_parameter_combinations.py

    if [ $? -eq 0 ]; then
        print_success "Parameter combinations generated successfully"
        preview_params
    else
        print_error "Failed to generate parameter combinations"
        exit 1
    fi
}

# Function: Preview parameter combinations
preview_params() {
    if [ ! -f "$PARAM_FILE" ]; then
        print_error "Parameter file $PARAM_FILE not found!"
        print_info "Run: ./manage_array_jobs.sh generate"
        exit 1
    fi

    echo ""
    print_info "Parameter combinations (first 10):"
    echo ""

    # Print header
    head -1 "$PARAM_FILE" | awk -F',' '{printf "%-4s %-5s %-4s %-7s %-7s %-9s %-6s %-11s %-6s %-5s %-7s %-9s\n", "ID", $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11}'
    echo "--------------------------------------------------------------------------------------------------------"

    # Print first 10 combinations
    tail -n +2 "$PARAM_FILE" | head -10 | nl -w3 | awk -F',' '{printf "%-4s %-5s %-4s %-7s %-7s %-9s %-6s %-11s %-6s %-5s %-7s %-9s\n", $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12}'

    TOTAL=$(tail -n +2 "$PARAM_FILE" | wc -l)
    echo ""
    print_info "Total combinations: $TOTAL"
    echo ""
}

# Function: Submit array job
submit_job() {
    if [ ! -f "$PARAM_FILE" ]; then
        print_error "Parameter file $PARAM_FILE not found!"
        print_info "Run: ./manage_array_jobs.sh generate"
        exit 1
    fi

    TOTAL=$(tail -n +2 "$PARAM_FILE" | wc -l)

    echo ""
    print_info "Submitting array job with $TOTAL tasks..."
    echo ""

    # Ask for confirmation
    read -p "Do you want to submit $TOTAL simulation jobs? (y/n) " -n 1 -r
    echo ""

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        JOB_ID=$(sbatch submit_array.sh | awk '{print $4}')

        if [ $? -eq 0 ]; then
            print_success "Array job submitted successfully!"
            print_info "Job ID: $JOB_ID"
            print_info "Array Tasks: 1-$TOTAL"
            echo ""
            print_info "Monitor jobs with:"
            echo "  squeue -u \$USER"
            echo "  ./manage_array_jobs.sh status"
            echo ""
            print_info "View logs in:"
            echo "  logs/fccee_array_${JOB_ID}_*.out"
            echo "  logs/fccee_array_${JOB_ID}_*.err"
        else
            print_error "Failed to submit array job"
            exit 1
        fi
    else
        print_warning "Job submission cancelled"
    fi
}

# Function: Check job status
check_status() {
    print_info "Checking array job status..."
    echo ""

    # Get all fccee_array jobs for current user
    squeue -u $USER -n fccee_array -o "%.18i %.9P %.30j %.8u %.8T %.10M %.9l %.6D %R" 2>/dev/null

    if [ $? -ne 0 ] || [ $(squeue -u $USER -n fccee_array 2>/dev/null | wc -l) -le 1 ]; then
        print_warning "No array jobs found"
    fi

    echo ""
    print_info "Summary:"
    RUNNING=$(squeue -u $USER -n fccee_array -t RUNNING 2>/dev/null | tail -n +2 | wc -l)
    PENDING=$(squeue -u $USER -n fccee_array -t PENDING 2>/dev/null | tail -n +2 | wc -l)

    echo "  Running: $RUNNING"
    echo "  Pending: $PENDING"
    echo ""
}

# Function: Cancel all array jobs
cancel_jobs() {
    print_warning "Cancelling all fccee_array jobs..."
    echo ""

    # Get job IDs
    JOB_IDS=$(squeue -u $USER -n fccee_array -h -o "%A" 2>/dev/null | sort -u)

    if [ -z "$JOB_IDS" ]; then
        print_warning "No array jobs to cancel"
        return
    fi

    # Ask for confirmation
    read -p "Are you sure you want to cancel all array jobs? (y/n) " -n 1 -r
    echo ""

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        for JOB_ID in $JOB_IDS; do
            scancel $JOB_ID
            print_info "Cancelled job $JOB_ID"
        done
        print_success "All array jobs cancelled"
    else
        print_warning "Cancellation aborted"
    fi
}

# Function: Clean up log files
clean_logs() {
    print_info "Cleaning up old log files..."
    echo ""

    if [ ! -d "logs" ]; then
        print_warning "No logs directory found"
        return
    fi

    LOG_COUNT=$(ls logs/fccee_array_*.out logs/fccee_array_*.err 2>/dev/null | wc -l)

    if [ $LOG_COUNT -eq 0 ]; then
        print_warning "No log files to clean"
        return
    fi

    echo "Found $LOG_COUNT log files"
    read -p "Do you want to delete all array job log files? (y/n) " -n 1 -r
    echo ""

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -f logs/fccee_array_*.out logs/fccee_array_*.err
        print_success "Log files cleaned"
    else
        print_warning "Cleaning cancelled"
    fi
}

# Function: Show help
show_help() {
    echo "FCCee Array Job Management Script"
    echo ""
    echo "Usage: ./manage_array_jobs.sh [command]"
    echo ""
    echo "Commands:"
    echo "  generate  - Generate parameter combinations CSV"
    echo "  preview   - Preview parameter combinations"
    echo "  submit    - Submit array job"
    echo "  status    - Check status of running array jobs"
    echo "  cancel    - Cancel all array jobs"
    echo "  clean     - Clean up old log files"
    echo "  help      - Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./manage_array_jobs.sh generate    # Generate parameters"
    echo "  ./manage_array_jobs.sh submit      # Submit all jobs"
    echo "  ./manage_array_jobs.sh status      # Check job status"
    echo ""
}

# Main script logic
case "$1" in
    generate)
        generate_params
        ;;
    preview)
        preview_params
        ;;
    submit)
        submit_job
        ;;
    status)
        check_status
        ;;
    cancel)
        cancel_jobs
        ;;
    clean)
        clean_logs
        ;;
    help|--help|-h|"")
        show_help
        ;;
    *)
        print_error "Unknown command: $1"
        echo ""
        show_help
        exit 1
        ;;
esac
