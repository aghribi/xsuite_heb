#!/usr/bin/env python3
"""
Generate all parameter combinations for array job submission.
Creates a CSV file with all parameter combinations.
"""

import itertools
import csv

# Define parameter ranges
parameters = {
    'wake': [0, 1],
    'ibs': [0, 1],
    'damper': [0, 1],
    'jitter': [1],
    'origin': ['map', 'lattice'],
    'ramp': [0, 1],
    'particles': [int(1e6)],
    'turns': [2443],
    'mode': ['z'],
    'kernel': ['cpu'],
    'comp': ['ccin2p3']
}

# Generate all combinations
keys = list(parameters.keys())
values = [parameters[key] for key in keys]
combinations = list(itertools.product(*values))

# Write to CSV file
output_file = 'parameter_combinations.csv'
with open(output_file, 'w', newline='') as csvfile:
    writer = csv.writer(csvfile)

    # Write header
    writer.writerow(keys)

    # Write all combinations
    for combo in combinations:
        writer.writerow(combo)

print(f"Generated {len(combinations)} parameter combinations")
print(f"Saved to: {output_file}")
print(f"\nFirst few combinations:")
for i, combo in enumerate(combinations[:5]):
    param_dict = dict(zip(keys, combo))
    print(f"  {i+1}: wake={param_dict['wake']}, ibs={param_dict['ibs']}, "
          f"damper={param_dict['damper']}, origin={param_dict['origin']}, "
          f"ramp={param_dict['ramp']}")
print(f"  ...")
print(f"Total: {len(combinations)} combinations")
