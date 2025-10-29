#!/bin/bash

# Array of bunch intensities to scan (scientific notation)
intensities=(1.0e10 1.5e10 2.0e10 2.5e10 3.0e10 3.5e10 4.0e10 4.5e10 5.0e10 5.5e10)

# Create output directory if it doesn't exist
mkdir -p _outputs

# Loop through intensities
for intensity in "${intensities[@]}"
do
    # Create unique filename for each intensity
    output_file="_outputs/map_intensity_${intensity}.json"
    
    echo "Running simulation for bunch intensity: ${intensity}"
    
    # Run Python script with current intensity
    python map_phd.py --bunch_intensity ${intensity} 
    
    echo "Completed simulation for intensity: ${intensity}"
done

echo "All simulations completed"
