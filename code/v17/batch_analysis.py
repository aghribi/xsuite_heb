#!/usr/bin/env python3
"""
Batch analysis of SLURM simulation results.

This script scans a results directory, loads all HDF5 files, and generates
comparison plots for different parameter configurations.

Usage:
    # Analyze all results in default directory
    python batch_analysis.py

    # Analyze specific directory
    python batch_analysis.py --results-dir _results/results_bench/

    # Save plots to specific directory
    python batch_analysis.py --output-dir analysis_plots/
"""

import os
import sys
import argparse
import h5py
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from collections import defaultdict


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Batch analysis of FCCee simulation results'
    )

    parser.add_argument('--results-dir', type=str,
                        default='_results/results_bench',
                        help='Directory containing result folders (default: _results/results_bench)')
    parser.add_argument('--output-dir', type=str,
                        default='analysis_plots',
                        help='Directory to save plots (default: analysis_plots)')
    parser.add_argument('--pattern', type=str,
                        default='*',
                        help='Pattern to filter result directories (default: *)')
    parser.add_argument('--normalized', action='store_true',
                        help='Use normalized emittances instead of geometric')

    return parser.parse_args()


def find_result_files(results_dir, pattern='*'):
    """Find all output_0.h5 files in subdirectories."""
    results_path = Path(results_dir)

    if not results_path.exists():
        print(f"❌ Results directory not found: {results_dir}")
        return []

    files = []
    for dir_path in results_path.glob(pattern):
        if dir_path.is_dir():
            h5_file = dir_path / 'output_0.h5'
            if h5_file.exists():
                files.append({
                    'path': str(h5_file),
                    'dir_name': dir_path.name,
                    'params': parse_dir_name(dir_path.name)
                })

    return files


def parse_dir_name(dir_name):
    """Extract parameters from directory name."""
    params = {
        'wake': None,
        'ibs': None,
        'damper': None,
        'jitter': None,
        'origin': None,
        'ramp': None,
    }

    # Try to parse pattern: origin_date_w#_ibs#_d#_j#[_ramp]
    parts = dir_name.split('_')

    for i, part in enumerate(parts):
        if part.startswith('w') and part[1:].isdigit():
            params['wake'] = int(part[1:])
        elif part.startswith('ibs') and part[3:].isdigit():
            params['ibs'] = int(part[3:])
        elif part.startswith('d') and part[1:].isdigit():
            params['damper'] = int(part[1:])
        elif part.startswith('j') and part[1:].isdigit():
            params['jitter'] = int(part[1:])
        elif part == 'lattice' or part == 'map':
            params['origin'] = part
        elif part == 'ramp':
            params['ramp'] = 1

    return params


def load_h5_data(filepath):
    """Load data from HDF5 file."""
    data = {}

    try:
        with h5py.File(filepath, 'r') as f:
            # Load from 'bunch' group
            if 'bunch' in f:
                for key in f['bunch'].keys():
                    data[key] = f['bunch'][key][:]

            # Load from 'tunes' group
            if 'tunes' in f:
                for key in f['tunes'].keys():
                    data[key] = f['tunes'][key][:]

        # Create turn array
        if 'sigma_z' in data:
            data['turns'] = np.arange(len(data['sigma_z']))

    except Exception as e:
        print(f"  ⚠️  Error loading {filepath}: {e}")

    return data


def group_by_parameter(results, param_name):
    """Group results by a specific parameter."""
    groups = defaultdict(list)

    for result in results:
        param_value = result['params'].get(param_name)
        if param_value is not None:
            groups[param_value].append(result)

    return groups


def plot_comparison(results, output_dir, normalized=True):
    """Create comparison plots for different configurations."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    emit_x_key = 'emit_nx' if normalized else 'emit_x'
    emit_y_key = 'emit_ny' if normalized else 'emit_y'
    prefix = 'Normalized ' if normalized else 'Geometric '

    # Plot 1: Compare wake effect (all other params constant)
    print("\nGenerating wake comparison plots...")
    wake_groups = group_by_parameter(results, 'wake')

    if 0 in wake_groups and 1 in wake_groups:
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Wake Field Effect Comparison')

        for wake_val, group in wake_groups.items():
            label_prefix = 'Wake ON' if wake_val == 1 else 'Wake OFF'

            for result in group[:5]:  # Plot first 5 of each
                data = load_h5_data(result['path'])
                params = result['params']
                label = f"{label_prefix} (ibs={params['ibs']}, d={params['damper']})"

                if emit_x_key in data:
                    axes[0, 0].plot(data['turns'], data[emit_x_key],
                                    label=label, alpha=0.7)
                if 'sigma_z' in data:
                    axes[0, 1].plot(data['turns'], data['sigma_z'],
                                    label=label, alpha=0.7)
                if 'sigma_e' in data:
                    axes[1, 0].plot(data['turns'], data['sigma_e'],
                                    label=label, alpha=0.7)
                if 'emit_s' in data:
                    axes[1, 1].plot(data['turns'], data['emit_s'],
                                    label=label, alpha=0.7)

        axes[0, 0].set_xlabel('Turn')
        axes[0, 0].set_ylabel(f'{prefix}ε_x [m]')
        axes[0, 0].set_title(f'{prefix}Horizontal Emittance')
        axes[0, 0].legend(fontsize=8)
        axes[0, 0].grid(True, alpha=0.3)

        axes[0, 1].set_xlabel('Turn')
        axes[0, 1].set_ylabel('σ_z [m]')
        axes[0, 1].set_title('Bunch Length')
        axes[0, 1].legend(fontsize=8)
        axes[0, 1].grid(True, alpha=0.3)

        axes[1, 0].set_xlabel('Turn')
        axes[1, 0].set_ylabel('σ_δ')
        axes[1, 0].set_title('Energy Spread')
        axes[1, 0].legend(fontsize=8)
        axes[1, 0].grid(True, alpha=0.3)

        axes[1, 1].set_xlabel('Turn')
        axes[1, 1].set_ylabel('ε_s [m]')
        axes[1, 1].set_title('Longitudinal Emittance')
        axes[1, 1].legend(fontsize=8)
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        save_path = output_path / 'wake_comparison.png'
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved: {save_path}")
        plt.close()

    # Plot 2: Compare IBS effect
    print("\nGenerating IBS comparison plots...")
    ibs_groups = group_by_parameter(results, 'ibs')

    if 0 in ibs_groups and 1 in ibs_groups:
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Intrabeam Scattering (IBS) Effect Comparison')

        for ibs_val, group in ibs_groups.items():
            label_prefix = 'IBS ON' if ibs_val == 1 else 'IBS OFF'

            for result in group[:5]:
                data = load_h5_data(result['path'])
                params = result['params']
                label = f"{label_prefix} (w={params['wake']}, d={params['damper']})"

                if emit_x_key in data:
                    axes[0, 0].plot(data['turns'], data[emit_x_key],
                                    label=label, alpha=0.7)
                if emit_y_key in data:
                    axes[0, 1].plot(data['turns'], data[emit_y_key],
                                    label=label, alpha=0.7)
                if 'sigma_z' in data:
                    axes[1, 0].plot(data['turns'], data['sigma_z'],
                                    label=label, alpha=0.7)
                if 'sigma_e' in data:
                    axes[1, 1].plot(data['turns'], data['sigma_e'],
                                    label=label, alpha=0.7)

        axes[0, 0].set_xlabel('Turn')
        axes[0, 0].set_ylabel(f'{prefix}ε_x [m]')
        axes[0, 0].set_title(f'{prefix}Horizontal Emittance')
        axes[0, 0].legend(fontsize=8)
        axes[0, 0].grid(True, alpha=0.3)

        axes[0, 1].set_xlabel('Turn')
        axes[0, 1].set_ylabel(f'{prefix}ε_y [m]')
        axes[0, 1].set_title(f'{prefix}Vertical Emittance')
        axes[0, 1].legend(fontsize=8)
        axes[0, 1].grid(True, alpha=0.3)

        axes[1, 0].set_xlabel('Turn')
        axes[1, 0].set_ylabel('σ_z [m]')
        axes[1, 0].set_title('Bunch Length')
        axes[1, 0].legend(fontsize=8)
        axes[1, 0].grid(True, alpha=0.3)

        axes[1, 1].set_xlabel('Turn')
        axes[1, 1].set_ylabel('σ_δ')
        axes[1, 1].set_title('Energy Spread')
        axes[1, 1].legend(fontsize=8)
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        save_path = output_path / 'ibs_comparison.png'
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved: {save_path}")
        plt.close()

    # Plot 3: Compare tracking modes (lattice vs map)
    print("\nGenerating tracking mode comparison plots...")
    origin_groups = group_by_parameter(results, 'origin')

    if 'lattice' in origin_groups and 'map' in origin_groups:
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Tracking Mode Comparison (Lattice vs Map)')

        for origin_val, group in origin_groups.items():
            for result in group[:5]:
                data = load_h5_data(result['path'])
                params = result['params']
                label = f"{origin_val} (w={params['wake']}, ibs={params['ibs']})"

                if emit_x_key in data:
                    axes[0, 0].plot(data['turns'], data[emit_x_key],
                                    label=label, alpha=0.7)
                if emit_y_key in data:
                    axes[0, 1].plot(data['turns'], data[emit_y_key],
                                    label=label, alpha=0.7)
                if 'sigma_z' in data:
                    axes[1, 0].plot(data['turns'], data['sigma_z'],
                                    label=label, alpha=0.7)
                if 'emit_s' in data:
                    axes[1, 1].plot(data['turns'], data['emit_s'],
                                    label=label, alpha=0.7)

        axes[0, 0].set_xlabel('Turn')
        axes[0, 0].set_ylabel(f'{prefix}ε_x [m]')
        axes[0, 0].set_title(f'{prefix}Horizontal Emittance')
        axes[0, 0].legend(fontsize=8)
        axes[0, 0].grid(True, alpha=0.3)

        axes[0, 1].set_xlabel('Turn')
        axes[0, 1].set_ylabel(f'{prefix}ε_y [m]')
        axes[0, 1].set_title(f'{prefix}Vertical Emittance')
        axes[0, 1].legend(fontsize=8)
        axes[0, 1].grid(True, alpha=0.3)

        axes[1, 0].set_xlabel('Turn')
        axes[1, 0].set_ylabel('σ_z [m]')
        axes[1, 0].set_title('Bunch Length')
        axes[1, 0].legend(fontsize=8)
        axes[1, 0].grid(True, alpha=0.3)

        axes[1, 1].set_xlabel('Turn')
        axes[1, 1].set_ylabel('ε_s [m]')
        axes[1, 1].set_title('Longitudinal Emittance')
        axes[1, 1].legend(fontsize=8)
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        save_path = output_path / 'tracking_mode_comparison.png'
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved: {save_path}")
        plt.close()


def generate_summary_report(results, output_dir):
    """Generate text summary of all results."""
    output_path = Path(output_dir)
    report_path = output_path / 'summary_report.txt'

    with open(report_path, 'w') as f:
        f.write("="*80 + "\n")
        f.write("BATCH ANALYSIS SUMMARY REPORT\n")
        f.write("="*80 + "\n\n")

        f.write(f"Total configurations: {len(results)}\n\n")

        # Group by parameters
        f.write("Configuration breakdown:\n")
        f.write("-" * 40 + "\n")

        for param in ['wake', 'ibs', 'damper', 'jitter', 'origin']:
            groups = group_by_parameter(results, param)
            f.write(f"\n{param.upper()}:\n")
            for value, group in sorted(groups.items()):
                f.write(f"  {value}: {len(group)} configurations\n")

        f.write("\n" + "="*80 + "\n")
        f.write("INDIVIDUAL RESULTS\n")
        f.write("="*80 + "\n\n")

        for i, result in enumerate(results, 1):
            f.write(f"{i}. {result['dir_name']}\n")
            f.write(f"   Path: {result['path']}\n")
            f.write(f"   Parameters:\n")
            for key, value in result['params'].items():
                if value is not None:
                    f.write(f"     {key}: {value}\n")
            f.write("\n")

    print(f"\n  ✓ Saved summary report: {report_path}")


def main():
    """Main execution function."""
    args = parse_arguments()

    print("="*80)
    print("BATCH ANALYSIS")
    print("="*80)
    print(f"Results directory: {args.results_dir}")
    print(f"Output directory: {args.output_dir}")
    print(f"Pattern filter: {args.pattern}")
    print("="*80)
    print()

    # Find all result files
    print("Scanning for result files...")
    results = find_result_files(args.results_dir, args.pattern)

    if not results:
        print(f"❌ No result files found in {args.results_dir}")
        print(f"   Looking for pattern: {args.pattern}/**/output_0.h5")
        return 1

    print(f"✓ Found {len(results)} result files")
    print()

    # Generate plots
    print("Generating comparison plots...")
    plot_comparison(results, args.output_dir, normalized=args.normalized)

    # Generate summary report
    print("\nGenerating summary report...")
    generate_summary_report(results, args.output_dir)

    print()
    print("="*80)
    print("✅ BATCH ANALYSIS COMPLETE")
    print("="*80)
    print(f"Output directory: {args.output_dir}")
    print()
    print("Generated files:")
    print(f"  - wake_comparison.png")
    print(f"  - ibs_comparison.png")
    print(f"  - tracking_mode_comparison.png")
    print(f"  - summary_report.txt")
    print("="*80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
