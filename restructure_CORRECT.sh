#!/bin/bash

##############################################################################
# CORRECT Repository Restructuring Script
#
# Keeps code/ folder structure:
#   - Master: all code/v*/ directories tracked
#   - Each version branch: only code/vX/ tracked
#   - Files stay on disk, excluded via .gitignore
##############################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

VERSIONS=("v0" "v1" "v2" "v3" "v4" "v4_bis" "v5" "v6" "v7" "v8" "v9" "v10" "v11" "v12" "v13" "v14" "v15" "v16")

print_success() { echo -e "${GREEN}✓ $1${NC}"; }
print_warning() { echo -e "${YELLOW}⚠ $1${NC}"; }
print_error() { echo -e "${RED}✗ $1${NC}"; }
print_info() { echo -e "${BLUE}ℹ $1${NC}"; }

##############################################################################
# Create Version Branch Gitignore
##############################################################################

create_version_gitignore() {
    local version=$1
    
    cat > .gitignore << EOF
# Python
__pycache__/
*.pyc
*.py[cod]
.pytest_cache/

# IDEs
.idea/
.vscode/
*.swp

# OS
.DS_Store
Thumbs.db

# Environments
.env*
venv/
env/
.venv/

# Logs
*.log
*.out

# Large files
*.h5
*.hdf5
**/_outputs/*.h5
**/_log/*.log
**/output_*_temp.h5
**/map_*.json
!**/_inputs/map_*.json
line_output*.json

# Temporary
**/delete_me/
part.json
mon.json

# ===== BRANCH EXCLUSIONS =====
# Exclude version_summary and other code versions
version_summary/
pdf-forge-exports/

# Exclude all code versions
code/v0/
code/v1/
code/v2/
code/v3/
code/v4/
code/v4_bis/
code/v5/
code/v6/
code/v7/
code/v8/
code/v9/
code/v10/
code/v11/
code/v12/
code/v13/
code/v14/
code/v15/
code/v16/
code/test_script/
code/presentation_CEI/
code/wakes_examples/
code/README.md
code/.activate
code/test_script.zip

# UNIGNORE current version
!code/$version/
!code/$version/**
EOF
}

##############################################################################
# Create One Version Branch
##############################################################################

create_one_branch() {
    local version=$1

    print_info "Creating branch: $version"

    if [[ ! -d "code/$version" ]]; then
        print_error "Directory code/$version not found!"
        return 1
    fi

    if git show-ref --verify --quiet refs/heads/$version; then
        print_warning "Branch $version exists!"
        read -p "Delete and recreate? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            git branch -D $version
        else
            return 0
        fi
    fi

    git checkout master 2>/dev/null || git checkout main
    git checkout -b $version

    create_version_gitignore "$version"

    # Remove other versions from tracking
    for v in "${VERSIONS[@]}"; do
        [[ "$v" != "$version" ]] && git rm -rf --cached "code/$v/" 2>/dev/null || true
    done

    git rm -rf --cached version_summary/ 2>/dev/null || true
    git rm -rf --cached pdf-forge-exports/ 2>/dev/null || true
    git rm -rf --cached code/test_script/ 2>/dev/null || true
    git rm -rf --cached code/presentation_CEI/ 2>/dev/null || true
    git rm -rf --cached code/wakes_examples/ 2>/dev/null || true
    git rm --cached code/README.md 2>/dev/null || true
    git rm --cached code/.activate 2>/dev/null || true
    git rm --cached code/test_script.zip 2>/dev/null || true

    git add -A
    git commit -m "Create $version branch - tracks only code/$version/" || true

    print_success "Branch $version created (tracks code/$version/)"

    git checkout master 2>/dev/null || git checkout main
    return 0
}

##############################################################################
# Main Menu
##############################################################################

show_menu() {
    echo
    echo "=========================================="
    echo "  Repository Restructuring"
    echo "=========================================="
    echo "  1) Test - Create v15 branch"
    echo "  2) Create specific branch"
    echo "  3) Create ALL branches (v0-v16)"
    echo "  4) Show status"
    echo "  0) Exit"
    echo
}

main() {
    if ! git rev-parse --git-dir > /dev/null 2>&1; then
        print_error "Not in a git repository!"
        exit 1
    fi

    while true; do
        show_menu
        read -p "Choice: " choice

        case $choice in
            1) create_one_branch "v15" ;;
            2)
                read -p "Version (e.g., v15): " ver
                create_one_branch "$ver"
                ;;
            3)
                print_warning "Creating ALL branches..."
                read -p "Continue? (y/N): " -n 1 -r
                echo
                if [[ $REPLY =~ ^[Yy]$ ]]; then
                    for v in "${VERSIONS[@]}"; do
                        create_one_branch "$v"
                    done
                fi
                ;;
            4)
                echo "Current: $(git branch --show-current)"
                echo "Branches:"
                git branch | grep -E "v[0-9]|master" || echo "  (none)"
                ;;
            0) exit 0 ;;
            *) print_error "Invalid choice" ;;
        esac

        echo
        read -p "Press Enter to continue..."
    done
}

main "$@"
