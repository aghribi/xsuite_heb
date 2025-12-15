#!/bin/bash

##############################################################################
# Repository Restructuring Script
#
# Purpose: Restructure xsuite_heb repository so that:
#   - Each version (v0-v16, v4_bis) becomes a separate branch
#   - Main/master branch contains only version_summary and shared resources
#   - Shared resources (input_data, results, etc.) are present in all branches
#
# Created: 2025-12-15
# Author: Automated script for Adnan Ghribi
##############################################################################

set -e  # Exit on error
set -u  # Exit on undefined variable

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
VERSIONS=("v0" "v1" "v2" "v3" "v4" "v4_bis" "v5" "v6" "v7" "v8" "v9" "v10" "v11" "v12" "v13" "v14" "v15" "v16")
SHARED_RESOURCES=("input_data" "results" "XS.yml" "conda_list_xsuite.yml" ".github" "tests" ".gitignore" "README.md")
DRY_RUN=false

##############################################################################
# Helper Functions
##############################################################################

print_header() {
    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

##############################################################################
# Pre-flight Checks
##############################################################################

preflight_checks() {
    print_header "Pre-flight Checks"

    # Check if we're in a git repository
    if ! git rev-parse --git-dir > /dev/null 2>&1; then
        print_error "Not in a git repository!"
        exit 1
    fi
    print_success "Git repository detected"

    # Check if working directory is clean
    if [[ -n $(git status --porcelain) ]]; then
        print_warning "Working directory is not clean!"
        echo "Modified files:"
        git status --short
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            print_error "Aborted by user"
            exit 1
        fi
    else
        print_success "Working directory is clean"
    fi

    # Check current branch
    CURRENT_BRANCH=$(git branch --show-current)
    print_info "Current branch: $CURRENT_BRANCH"

    # Check if backup branch exists
    if git show-ref --verify --quiet refs/heads/backup-before-restructure-$(date +%Y%m%d); then
        print_success "Backup branch exists: backup-before-restructure-$(date +%Y%m%d)"
    else
        print_warning "Backup branch not found. Creating one now..."
        git branch backup-before-restructure-$(date +%Y%m%d)
        print_success "Backup branch created: backup-before-restructure-$(date +%Y%m%d)"
    fi

    # Verify all version directories exist
    print_info "Checking version directories..."
    for version in "${VERSIONS[@]}"; do
        if [[ ! -d "code/$version" ]]; then
            print_warning "Directory code/$version not found (will skip)"
        else
            size=$(du -sh "code/$version" | cut -f1)
            print_success "Found $version ($size)"
        fi
    done

    echo
}

##############################################################################
# Clean up large ignored files
##############################################################################

cleanup_large_files() {
    print_header "Cleaning Up Large Ignored Files"

    print_info "Removing large files that should be ignored..."

    # Remove large .h5 files (already in .gitignore)
    print_info "Removing .h5 and .hdf5 files..."
    find . -type f \( -name "*.h5" -o -name "*.hdf5" \) -not -path "./.git/*" -delete 2>/dev/null || true

    # Remove large temporary JSON files
    print_info "Removing large temporary files..."
    find . -type f -name "*_temp.h5" -not -path "./.git/*" -delete 2>/dev/null || true
    find . -type f -name "*_temp.json" -not -path "./.git/*" -delete 2>/dev/null || true

    # Remove delete_me directories
    print_info "Removing delete_me directories..."
    find . -type d -name "delete_me*" -not -path "./.git/*" -exec rm -rf {} + 2>/dev/null || true

    # Remove large map files
    print_info "Removing large map JSON files..."
    find . -type f -name "map_*.json" -size +10M -not -path "./.git/*" -not -path "*/_inputs/*" -delete 2>/dev/null || true
    find . -type f -name "line_output*.json" -not -path "./.git/*" -delete 2>/dev/null || true

    print_success "Large files cleaned up"
}

##############################################################################
# Create Version Branches
##############################################################################

create_version_branch() {
    local version=$1
    local branch_name=$version

    print_info "Creating branch: $branch_name"

    # Check if version directory exists
    if [[ ! -d "code/$version" ]]; then
        print_warning "Skipping $version - directory not found"
        return
    fi

    # Switch to master/main
    git checkout master 2>/dev/null || git checkout main

    # Delete branch if it already exists
    if git show-ref --verify --quiet refs/heads/$branch_name; then
        print_warning "Branch $branch_name already exists. Deleting..."
        git branch -D $branch_name
    fi

    # Create new branch
    git checkout -b $branch_name

    # Move version content to root
    print_info "  Moving code/$version/* to root..."
    if [[ -d "code/$version" ]]; then
        # Copy version content to root
        cp -r code/$version/* ./ 2>/dev/null || true
        cp -r code/$version/.??* ./ 2>/dev/null || true
    fi

    # Remove all version directories except shared resources
    print_info "  Removing other version directories..."
    rm -rf code/
    rm -rf version_summary/
    rm -rf pdf-forge-exports/

    # Keep shared resources (they're already in the root)
    print_info "  Preserving shared resources..."
    # Shared resources are: input_data, results, XS.yml, conda_list_xsuite.yml, .github, tests, .gitignore, README.md

    # Stage all changes
    git add -A

    # Commit
    git commit -m "Restructure: $version as standalone branch

- Moved code/$version/* to root
- Removed other version directories
- Kept shared resources (input_data, results, configs, etc.)
- Part of repository restructuring (2025-12-15)" || print_warning "  No changes to commit for $version"

    print_success "Branch $branch_name created and configured"
}

##############################################################################
# Create All Version Branches
##############################################################################

create_all_version_branches() {
    print_header "Creating Version Branches"

    for version in "${VERSIONS[@]}"; do
        echo
        create_version_branch "$version"
    done
}

##############################################################################
# Restructure Master Branch
##############################################################################

restructure_master_branch() {
    print_header "Restructuring Master Branch"

    # Switch to master
    git checkout master 2>/dev/null || git checkout main

    print_info "Cleaning up master branch..."

    # Move version_summary contents to root
    if [[ -d "version_summary" ]]; then
        print_info "Moving version_summary/* to root..."
        cp -r version_summary/* ./ 2>/dev/null || true
    fi

    # Remove directories that should not be in master
    print_info "Removing code/ directory..."
    rm -rf code/

    print_info "Removing version_summary/ directory..."
    rm -rf version_summary/

    print_info "Removing pdf-forge-exports/ directory..."
    rm -rf pdf-forge-exports/

    # Keep shared resources
    print_info "Preserving shared resources (input_data, results, etc.)..."
    # These should already exist and be preserved

    # Stage all changes
    git add -A

    # Commit
    git commit -m "Restructure: Master as version summary

- Moved version_summary/* to root
- Removed code/ directory (versions now in separate branches)
- Kept shared resources (input_data, results, configs, etc.)
- Master branch now serves as project overview and version summary
- Part of repository restructuring (2025-12-15)" || print_warning "No changes to commit for master"

    print_success "Master branch restructured"
}

##############################################################################
# Generate Summary Report
##############################################################################

generate_report() {
    print_header "Restructuring Summary"

    echo "Branch Structure:"
    echo "================"
    git branch -a | grep -v "backup-before-restructure"

    echo -e "\nVersion Branches Created:"
    echo "========================"
    for version in "${VERSIONS[@]}"; do
        if git show-ref --verify --quiet refs/heads/$version; then
            echo -e "${GREEN}✓${NC} $version"
        else
            echo -e "${YELLOW}⚠${NC} $version (not created)"
        fi
    done

    echo -e "\n${BLUE}Repository Size by Branch:${NC}"
    echo "=========================="
    for version in "${VERSIONS[@]}"; do
        if git show-ref --verify --quiet refs/heads/$version; then
            size=$(git checkout $version 2>/dev/null && du -sh . 2>/dev/null | cut -f1 || echo "unknown")
            echo "$version: $size"
        fi
    done
    git checkout master 2>/dev/null || git checkout main

    print_success "Restructuring complete!"
}

##############################################################################
# Push to Remote
##############################################################################

push_to_remote() {
    print_header "Push to Remote Repository"

    read -p "Do you want to push all branches to remote? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "Checking remote..."

        if ! git remote get-url origin > /dev/null 2>&1; then
            print_error "No remote 'origin' found!"
            return 1
        fi

        REMOTE_URL=$(git remote get-url origin)
        print_info "Remote URL: $REMOTE_URL"

        read -p "Push all branches to this remote? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            print_info "Pushing all branches..."

            # Push backup branch
            print_info "Pushing backup branch..."
            git push -u origin backup-before-restructure-$(date +%Y%m%d)

            # Push master
            print_info "Pushing master..."
            git push -u origin master 2>/dev/null || git push -u origin main

            # Push all version branches
            for version in "${VERSIONS[@]}"; do
                if git show-ref --verify --quiet refs/heads/$version; then
                    print_info "Pushing $version..."
                    git push -u origin $version
                fi
            done

            print_success "All branches pushed to remote!"
        else
            print_warning "Push to remote cancelled"
        fi
    else
        print_warning "Push to remote skipped"
        print_info "To push manually later, use:"
        echo "  git push -u origin master"
        echo "  git push -u origin <branch-name>"
        echo "  # Or push all branches:"
        echo "  git push -u origin --all"
    fi
}

##############################################################################
# Show Next Steps
##############################################################################

show_next_steps() {
    print_header "Next Steps"

    echo "1. Review the branches:"
    echo "   git branch -a"
    echo ""
    echo "2. Check out a version branch:"
    echo "   git checkout v15"
    echo ""
    echo "3. Push to remote (if not done already):"
    echo "   git push -u origin --all"
    echo ""
    echo "4. Set up branch protection rules on GitHub/GitLab:"
    echo "   - Protect master/main branch"
    echo "   - Protect version branches"
    echo ""
    echo "5. Update README with new structure information"
    echo ""
    echo "6. Clean up backup branch when satisfied:"
    echo "   git branch -D backup-before-restructure-$(date +%Y%m%d)"
    echo ""
    print_info "Backup branch: backup-before-restructure-$(date +%Y%m%d)"
    print_warning "Keep the backup branch until you're satisfied with the restructuring!"
}

##############################################################################
# Main Execution
##############################################################################

main() {
    print_header "Repository Restructuring Script"

    echo "This script will:"
    echo "  1. Run pre-flight checks"
    echo "  2. Clean up large ignored files"
    echo "  3. Create a branch for each version (v0-v16, v4_bis)"
    echo "  4. Restructure master branch as version summary"
    echo "  5. Optionally push to remote"
    echo ""
    read -p "Continue? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_error "Aborted by user"
        exit 1
    fi

    # Execute steps
    preflight_checks
    cleanup_large_files
    create_all_version_branches
    restructure_master_branch
    generate_report
    push_to_remote
    show_next_steps

    print_success "All done!"
}

# Run main function
main "$@"
