# Repository Restructuring Guide

**Date**: 2025-12-15
**Purpose**: Transform xsuite_heb repository from a monolithic structure to a multi-branch structure where each version has its own branch.

## Overview

This guide will help you restructure your repository so that:
- Each version (v0-v16, v4_bis) becomes a **separate branch**
- The **master branch** contains only version_summary documentation and shared resources
- **Shared resources** (input_data, results, configs) are present in all branches
- **Large files** are cleaned up and properly ignored

## What Has Been Prepared

### 1. Backup Branch
✓ Created: `backup-before-restructure-20251215`
- This is a complete snapshot of your current repository state
- You can always restore from this if needed

### 2. Updated .gitignore
✓ Enhanced [.gitignore](.gitignore) to exclude:
- Large .h5 and .hdf5 output files
- Temporary files (*_temp.h5, *_temp.json)
- Large generated map files
- Test/temporary directories

### 3. Large Files Analysis
✓ Created [LARGE_FILES_ANALYSIS.md](LARGE_FILES_ANALYSIS.md) documenting:
- All large files in the repository
- Size breakdown by version
- Recommendations for cleanup
- Estimated space savings (~3-4GB)

### 4. Automated Restructuring Script
✓ Created [restructure_repository.sh](restructure_repository.sh) which will:
- Run pre-flight safety checks
- Clean up large ignored files
- Create a branch for each version
- Restructure master branch
- Optionally push to remote

## Before Running the Script

### 1. Review Current State
```bash
# Check your git status
git status

# View all branches
git branch -a

# Check remote configuration
git remote -v
```

### 2. Review Large Files
Open [LARGE_FILES_ANALYSIS.md](LARGE_FILES_ANALYSIS.md) and decide:
- Which files should be removed
- Which files should be kept
- Whether to use Git LFS for essential large files

### 3. Ensure Clean Working Directory
```bash
# Commit any pending changes
git add .
git commit -m "Save work before restructuring"

# Or stash changes
git stash
```

## Running the Restructuring

### Step 1: Dry Run (Review the Script)
```bash
# Review the script first
cat restructure_repository.sh

# Check what it will do
head -100 restructure_repository.sh
```

### Step 2: Execute the Script
```bash
# Run the restructuring script
./restructure_repository.sh
```

The script will:
1. **Pre-flight Checks**
   - Verify git repository
   - Check working directory cleanliness
   - Verify backup branch exists
   - List all version directories

2. **Clean Up Large Files**
   - Remove .h5/.hdf5 files (already in .gitignore)
   - Remove temporary files
   - Remove large map JSON files
   - Clean up delete_me directories

3. **Create Version Branches**
   For each version (v0-v16, v4_bis):
   - Create new branch named after the version
   - Move code/vX/* to root of that branch
   - Remove other version directories
   - Keep shared resources (input_data, results, etc.)
   - Commit changes

4. **Restructure Master Branch**
   - Move version_summary/* to root
   - Remove code/ directory
   - Keep shared resources
   - Commit changes

5. **Push to Remote** (optional)
   - Prompt before pushing
   - Push backup branch
   - Push master branch
   - Push all version branches

## After Restructuring

### Verify the Structure

```bash
# List all branches
git branch -a

# Should show:
#   backup-before-restructure-20251215
# * master
#   v0
#   v1
#   v2
#   ...
#   v16
```

### Check Each Branch

```bash
# Switch to a version branch
git checkout v15

# View structure
ls -la

# Should see:
# - Version-specific files in root
# - input_data/
# - results/
# - XS.yml
# - conda_list_xsuite.yml
# - etc.
```

### Check Master Branch

```bash
# Switch to master
git checkout master

# View structure
ls -la

# Should see:
# - Version summary documentation
# - README.md, TIMELINE.md, etc.
# - Shared resources (input_data, results, configs)
# - NO code/ directory
```

## New Workflow

### Working with a Specific Version

```bash
# Switch to the version you want to work on
git checkout v15

# Make changes
# ... edit files ...

# Commit changes
git add .
git commit -m "Update v15: improve IBS calculation"

# Push to remote
git push origin v15
```

### Creating a New Version

```bash
# Start from the most recent version
git checkout v16

# Create new branch
git checkout -b v17

# Make your changes
# ... develop new features ...

# Commit and push
git add .
git commit -m "Create v17: add new feature"
git push -u origin v17
```

### Updating Documentation

```bash
# Switch to master
git checkout master

# Update version summary
# ... edit README.md, TIMELINE.md, etc. ...

# Commit and push
git add .
git commit -m "Update version summary documentation"
git push origin master
```

### Comparing Versions

```bash
# Compare two version branches
git diff v14..v15

# Compare specific files
git diff v14:single_track.py v15:single_track.py

# See commit history
git log v15 --oneline
```

## Repository Size

### Before Restructuring
```
Total: ~4-5GB (with large output files)
```

### After Restructuring (with cleanup)
```
Each version branch: 100MB - 1.5GB (depending on version)
Master branch: ~50MB (documentation + shared resources)
Total (all branches): ~2-3GB (after removing large outputs)
```

### Space Savings
- Removed large .h5 output files: ~2-3GB
- Removed temporary files: ~500MB
- Removed duplicate shared resources across versions: ~1GB
- **Total savings**: ~3-4GB

## Remote Repository Setup

### Push All Branches

```bash
# Push all branches at once
git push -u origin --all

# Or push individually
git push -u origin master
git push -u origin v0
git push -u origin v1
# ... etc.
```

### Set Up Branch Protection (GitHub/GitLab)

1. **Protect master branch**:
   - Require pull request reviews
   - Prevent force pushes
   - Prevent deletions

2. **Protect version branches** (optional):
   - Prevent force pushes to stable versions
   - Allow only authorized users to push

## Troubleshooting

### Script Fails or Stops

```bash
# Restore from backup
git checkout backup-before-restructure-20251215
git branch -D v0 v1 v2  # delete any partial branches
git checkout master
```

### Branch Already Exists

```bash
# Delete and recreate
git branch -D v15
./restructure_repository.sh  # re-run will recreate
```

### Large Files Still in Repository

```bash
# Remove from git history (USE WITH CAUTION)
git filter-branch --tree-filter 'rm -rf path/to/large/file' HEAD

# Or use BFG Repo-Cleaner (recommended)
# https://rtyley.github.io/bfg-repo-cleaner/
```

### Need to Add Missing Shared Resources

```bash
# Add to all branches using script
for branch in v0 v1 v2 v3 v4 v4_bis v5 v6 v7 v8 v9 v10 v11 v12 v13 v14 v15 v16; do
  git checkout $branch
  cp -r /path/to/shared/resource ./
  git add .
  git commit -m "Add shared resource"
done
git checkout master
```

## Rollback Plan

If you need to completely undo the restructuring:

```bash
# 1. Switch to backup branch
git checkout backup-before-restructure-20251215

# 2. Create new master from backup
git branch -M backup-before-restructure-20251215 master

# 3. Delete version branches
git branch -D v0 v1 v2 v3 v4 v4_bis v5 v6 v7 v8 v9 v10 v11 v12 v13 v14 v15 v16

# 4. Force push to remote (if needed)
git push -f origin master
```

## Best Practices Going Forward

### 1. Version Branches Are Stable
- Once a version branch is created, avoid major changes
- Bug fixes are okay
- New development should be in new version branches

### 2. Master Branch for Documentation
- Keep master branch as the "front page" of the repository
- Update version summary when new versions are added
- Use for project-wide documentation

### 3. Shared Resources
- When updating shared resources (input_data, configs), update in all relevant branches
- Consider using git submodules for large shared resources

### 4. New Versions
- Always branch from the most recent stable version
- Follow naming convention: v17, v18, etc.
- Update master branch documentation when creating new versions

### 5. Clean Up Regularly
- Remove large output files before committing
- Use .gitignore to prevent accidental commits of large files
- Run `git gc` periodically to clean up repository

## Summary

✅ **Completed**:
- Backup branch created
- .gitignore updated
- Large files documented
- Restructuring script created

📋 **Next Steps**:
1. Run `./restructure_repository.sh`
2. Verify branch structure
3. Push to remote
4. Update team about new workflow

🎯 **Result**:
- Clean, organized repository
- Each version isolated in its own branch
- Easy to navigate and understand
- Reduced repository size
- Better collaboration workflow

---

**Questions or Issues?**

If you encounter any problems:
1. Check the [LARGE_FILES_ANALYSIS.md](LARGE_FILES_ANALYSIS.md)
2. Review the script: [restructure_repository.sh](restructure_repository.sh)
3. Restore from backup: `git checkout backup-before-restructure-20251215`

**Remember**: You can always restore from the backup branch!
