#!/usr/bin/env python3
"""
Test script for ExperimentManager functionality.

Run with:
    python test_experiment_manager.py
"""

import os
import sys
import json
import shutil
import tempfile
import numpy as np

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _classes.experiment_manager import ExperimentManager, list_experiments, find_resumable_experiment


def test_experiment_creation():
    """Test creating a new experiment."""
    print("\n" + "="*60)
    print("TEST 1: Experiment Creation")
    print("="*60)

    config = {
        'n_macroparticles': 1000000,
        'n_turns': 2243,
        'mode': 'z',
        'jitter': True,
        'ibs': True,
        'wake': False,
        'transverse_damper': False,
        'origin': 'lattice',
        'kernel': 'omp',
        'comp': 'bench',  # Use bench to avoid creating in real PBS/SPS paths
    }

    # Create experiment with temp directory
    with tempfile.TemporaryDirectory() as tmpdir:
        # Override paths for testing
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        exp = ExperimentManager(config=config, comp='bench', rank=0, size=1)

        print(f"  Experiment ID: {exp.exp_id}")
        print(f"  PBS dir: {exp.pbs_dir}")
        print(f"  Config file: {exp.config_file}")
        print(f"  Metadata file: {exp.metadata_file}")

        # Verify files exist
        assert os.path.exists(exp.config_file), "Config file not created"
        assert os.path.exists(exp.metadata_file), "Metadata file not created"
        assert os.path.exists(exp.pbs_dir), "PBS directory not created"

        # Verify config content
        with open(exp.config_file, 'r') as f:
            saved_config = json.load(f)
        assert saved_config['n_turns'] == 2243, "Config not saved correctly"

        # Verify metadata content
        with open(exp.metadata_file, 'r') as f:
            metadata = json.load(f)
        assert metadata['status'] == 'initialized', "Status not initialized"
        assert metadata['total_turns'] == 2243, "Total turns not saved"

        print("  ✓ All files created correctly")
        print("  ✓ Config saved correctly")
        print("  ✓ Metadata initialized correctly")

    print("\nTEST 1 PASSED")
    return True


def test_checkpoint_save_load():
    """Test checkpoint save and load."""
    print("\n" + "="*60)
    print("TEST 2: Checkpoint Save/Load")
    print("="*60)

    config = {
        'n_macroparticles': 1000,
        'n_turns': 100,
        'mode': 'z',
        'ibs': False,
        'wake': False,
        'origin': 'lattice',
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        exp = ExperimentManager(config=config, comp='bench', rank=0, size=1)

        # Create mock particle data
        particles_dict = {
            'x': np.random.randn(1000),
            'px': np.random.randn(1000),
            'y': np.random.randn(1000),
            'py': np.random.randn(1000),
            'zeta': np.random.randn(1000),
            'delta': np.random.randn(1000),
            'state': np.ones(1000, dtype=np.int64),
        }

        # Save checkpoint
        exp.save_checkpoint(particles_dict, current_turn=50, force=True)

        print(f"  Checkpoint file: {exp.checkpoint_file}")
        print(f"  File size: {os.path.getsize(exp.checkpoint_file) / 1e3:.1f} KB")

        assert os.path.exists(exp.checkpoint_file), "Checkpoint file not created"

        # Verify metadata updated
        with open(exp.metadata_file, 'r') as f:
            metadata = json.load(f)
        assert metadata['completed_turns'] == 50, "Completed turns not updated"
        assert len(metadata['checkpoints']) == 1, "Checkpoint not recorded in metadata"

        # Load checkpoint
        checkpoint = exp.load_checkpoint()
        assert checkpoint is not None, "Checkpoint not loaded"
        assert checkpoint['current_turn'] == 50, "Current turn not restored"
        assert 'particles_dict' in checkpoint, "Particles not in checkpoint"
        assert 'x' in checkpoint['particles_dict'], "Particle x not in checkpoint"

        # Verify particle data integrity
        loaded_x = checkpoint['particles_dict']['x']
        assert np.allclose(loaded_x, particles_dict['x']), "Particle data corrupted"

        print("  ✓ Checkpoint saved correctly")
        print("  ✓ Metadata updated with checkpoint info")
        print("  ✓ Checkpoint loaded correctly")
        print("  ✓ Particle data integrity verified")

    print("\nTEST 2 PASSED")
    return True


def test_experiment_resume():
    """Test resuming an experiment."""
    print("\n" + "="*60)
    print("TEST 3: Experiment Resume")
    print("="*60)

    config = {
        'n_macroparticles': 1000,
        'n_turns': 100,
        'mode': 'z',
        'ibs': True,
        'wake': False,
        'origin': 'lattice',
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        # Create original experiment
        exp1 = ExperimentManager(config=config, comp='bench', rank=0, size=1)
        exp_id = exp1.exp_id

        # Save a checkpoint
        particles_dict = {'x': np.random.randn(100)}
        exp1.save_checkpoint(particles_dict, current_turn=30, force=True)
        exp1.mark_interrupted(30)

        print(f"  Created experiment: {exp_id}")
        print(f"  Interrupted at turn: 30")

        # Resume experiment
        exp2 = ExperimentManager(exp_id=exp_id, comp='bench', rank=0, size=1)

        assert exp2.is_resumed, "Experiment not marked as resumed"
        assert exp2.exp_id == exp_id, "Experiment ID mismatch"
        assert exp2.config['n_turns'] == 100, "Config not loaded correctly"

        # Check start turn
        start_turn = exp2.get_start_turn()
        assert start_turn == 30, f"Start turn should be 30, got {start_turn}"

        print(f"  Resumed experiment: {exp2.exp_id}")
        print(f"  Start turn: {start_turn}")
        print("  ✓ Experiment resumed correctly")
        print("  ✓ Config loaded from file")
        print("  ✓ Checkpoint restored")

    print("\nTEST 3 PASSED")
    return True


def test_list_experiments():
    """Test listing experiments."""
    print("\n" + "="*60)
    print("TEST 4: List Experiments")
    print("="*60)

    with tempfile.TemporaryDirectory() as tmpdir:
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        # Create multiple experiments
        configs = [
            {'n_turns': 100, 'ibs': True, 'wake': False, 'origin': 'lattice', 'mode': 'z'},
            {'n_turns': 200, 'ibs': False, 'wake': True, 'origin': 'map', 'mode': 'w'},
            {'n_turns': 300, 'ibs': True, 'wake': True, 'origin': 'lattice', 'mode': 'z'},
        ]

        exp_ids = []
        for i, config in enumerate(configs):
            exp = ExperimentManager(config=config, comp='bench', rank=0, size=1)
            exp_ids.append(exp.exp_id)
            if i == 1:
                exp.mark_completed(200)
            elif i == 2:
                exp.mark_interrupted(150)

        print(f"  Created {len(exp_ids)} experiments")

        # List all experiments
        all_exps = list_experiments()
        assert len(all_exps) == 3, f"Expected 3 experiments, got {len(all_exps)}"

        # List by status
        completed = list_experiments(status='completed')
        assert len(completed) == 1, f"Expected 1 completed, got {len(completed)}"

        interrupted = list_experiments(status='interrupted')
        assert len(interrupted) == 1, f"Expected 1 interrupted, got {len(interrupted)}"

        print(f"  Total experiments: {len(all_exps)}")
        print(f"  Completed: {len(completed)}")
        print(f"  Interrupted: {len(interrupted)}")
        print("  ✓ List experiments works correctly")
        print("  ✓ Status filtering works correctly")

    print("\nTEST 4 PASSED")
    return True


def test_find_resumable():
    """Test finding resumable experiments."""
    print("\n" + "="*60)
    print("TEST 5: Find Resumable Experiment")
    print("="*60)

    config = {
        'n_macroparticles': 1000,
        'n_turns': 100,
        'mode': 'z',
        'ibs': True,
        'wake': False,
        'transverse_damper': False,
        'jitter': False,
        'origin': 'lattice',
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        # Create and interrupt an experiment
        exp = ExperimentManager(config=config, comp='bench', rank=0, size=1)
        exp.mark_interrupted(50)
        original_id = exp.exp_id

        print(f"  Created interrupted experiment: {original_id}")

        # Find resumable with matching config
        found_id = find_resumable_experiment(config)
        assert found_id == original_id, f"Expected {original_id}, got {found_id}"

        # Find resumable with different config (should not match)
        different_config = config.copy()
        different_config['ibs'] = False
        not_found = find_resumable_experiment(different_config)
        assert not_found is None, "Should not find matching experiment"

        print(f"  Found resumable: {found_id}")
        print("  ✓ Find resumable works correctly")
        print("  ✓ Config matching works correctly")

    print("\nTEST 5 PASSED")
    return True


def test_paths():
    """Test that paths are correctly generated."""
    print("\n" + "="*60)
    print("TEST 6: Path Generation")
    print("="*60)

    config = {'n_turns': 100, 'mode': 'z', 'ibs': True, 'wake': False, 'origin': 'lattice'}

    with tempfile.TemporaryDirectory() as tmpdir:
        ExperimentManager.PBS_BASE = tmpdir
        ExperimentManager.SPS_BASE = tmpdir

        exp = ExperimentManager(config=config, comp='bench', rank=0, size=1)
        paths = exp.get_paths()

        print(f"  exp_id: {paths['exp_id']}")
        print(f"  pbs_dir: {paths['pbs_dir']}")
        print(f"  data_directory: {paths['data_directory']}")
        print(f"  output_statistics_file: {paths['output_statistics_file']}")

        assert 'exp_id' in paths, "exp_id not in paths"
        assert 'pbs_dir' in paths, "pbs_dir not in paths"
        assert 'res_directory' in paths, "res_directory not in paths (compatibility)"
        assert paths['output_statistics_file'].endswith('.h5'), "Output file should be .h5"

        print("  ✓ All required paths present")
        print("  ✓ Backward compatibility maintained")

    print("\nTEST 6 PASSED")
    return True


def run_all_tests():
    """Run all tests."""
    print("\n" + "="*60)
    print("EXPERIMENT MANAGER TESTS")
    print("="*60)

    tests = [
        test_experiment_creation,
        test_checkpoint_save_load,
        test_experiment_resume,
        test_list_experiments,
        test_find_resumable,
        test_paths,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            failed += 1
            print(f"\nTEST FAILED: {test.__name__}")
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "="*60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*60)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
