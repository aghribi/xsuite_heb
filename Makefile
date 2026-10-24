# Laptop entry points. SITE is one of sites/*.env (default cc).
#   make deploy SITE=jeanzay
#   make submit SITE=cc JOB=code/submit_tmci.sh ARGS="INTENSITY=5e10 WAKE=1" OPTS=--test
#   make status | logs ID=<jobid> | index | setup | envcheck | shell
#   make index SITE=cc; make summarise SITE=cc; make pull SITE=cc
#   make view SITE=cc ARGS='--study v22_tmci_scan'         (on the site)
#   make view-local SITE=cc ARGS='--study v22_tmci_scan'   (on the laptop, from results_views/cc/)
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

view-local:
	cd code/_analysis && uv run --project ../.. python views.py --store ../../results_views/$(SITE) $(ARGS)

.PHONY: deploy setup envcheck status index shell pull submit logs view summarise view-local
