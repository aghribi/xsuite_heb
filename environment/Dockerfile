# Simulation image. Built by .gitlab-ci.yml, tagged with the lock hash (tools/env-hash).
# Everything is pinned: base image by digest, conda packages by explicit URL + md5, pip packages by version.
FROM condaforge/miniforge3:26.7.2-0@sha256:569afc65b5338d35e276adf9a860025cd37a677659d19dcb71fc1d4c2063a94e

# xobjects compiles the tracking kernels at run time with the system C compiler; git gives the code version.
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev git && rm -rf /var/lib/apt/lists/*

COPY environment/Dockerfile environment/fccee_sim.conda.txt environment/fccee_sim.pip.txt /opt/lock/
RUN conda create -y -p /opt/fccee_sim --file /opt/lock/fccee_sim.conda.txt && conda clean -afy
RUN PYTHONNOUSERSITE=1 /opt/fccee_sim/bin/python -m pip install --no-cache-dir -r /opt/lock/fccee_sim.pip.txt

# Identity of the image, checked by code/_job_env.sh against the repo's lock files.
RUN cat /opt/lock/Dockerfile /opt/lock/fccee_sim.conda.txt /opt/lock/fccee_sim.pip.txt | sha256sum | cut -c1-12 > /opt/lock/HASH \
 && /opt/fccee_sim/bin/python -m pip freeze > /opt/lock/pip-freeze.txt \
 && gcc --version | head -1 > /opt/lock/gcc.txt

ENV PATH=/opt/fccee_sim/bin:$PATH \
    PYTHONNOUSERSITE=1
