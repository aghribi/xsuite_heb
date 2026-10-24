# Laptop entry points. SITE is one of sites/*.env (default cc).
#   make deploy SITE=jeanzay
#   make submit SITE=cc JOB=code/submit_tmci.sh ARGS="INTENSITY=5e10 WAKE=1" OPTS=--test
#   make status | logs ID=<jobid> | index | setup | envcheck | shell
#   make index SITE=cc; make summarise SITE=cc; make pull SITE=cc
#   make view SITE=cc ARGS='--study v22_tmci_scan'         (on the site)
#   tools/xsh runs | scan | compare | sites | view           (on the laptop, from results_views/<site>/)
SITE ?= cc

deploy setup envcheck status index shell pull:
	tools/site.sh $(SITE) $@

submit:
	tools/site.sh $(SITE) submit $(OPTS) $(JOB) $(ARGS)

logs:
	tools/site.sh $(SITE) logs $(ID)

view:
	tools/site.sh $(SITE) view $(ARGS)

summarise:
	tools/site.sh $(SITE) summarise $(ARGS)

.PHONY: deploy setup envcheck status index shell pull submit logs view summarise
