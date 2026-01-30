#!/bin/bash

MAP_TIME="0-03:00:00"
LATTICE_TIME="1-00:00:00"
PARTITION="htc"
QOS="normal"

CONFIGS=(
    "map"
    "map"
    "map"
    "map"
    "lattice"
    "lattice"
    "lattice"
    "lattice"
)

MAP_IDS=()
LAT_IDS=()

for i in "${!CONFIGS[@]}"; do
    if [ "${CONFIGS[$i]}" = "map" ]; then
        MAP_IDS+=("$i")
    else
        LAT_IDS+=("$i")
    fi
done

echo "Submitting MAP jobs: ${MAP_IDS[*]}"
if [ ${#MAP_IDS[@]} -gt 0 ]; then
    sbatch \
        --array=$(IFS=,; echo "${MAP_IDS[*]}") \
        --time=$MAP_TIME \
        --partition=$PARTITION \
        --qos=$QOS \
        fcc_array_worker.sh
fi

echo "Submitting LATTICE jobs: ${LAT_IDS[*]}"
if [ ${#LAT_IDS[@]} -gt 0 ]; then
    sbatch \
        --array=$(IFS=,; echo "${LAT_IDS[*]}") \
        --time=$LATTICE_TIME \
        --partition=$PARTITION \
        --qos=$QOS \
        fcc_array_worker.sh
fi
