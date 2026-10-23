# Laptop entry points. SITE is one of sites/*.env (default cc).
#   make deploy SITE=jeanzay
#   make submit SITE=cc JOB=code/submit_tmci.sh ARGS="INTENSITY=5e10 WAKE=1" OPTS=--test
#   make status | logs ID=<jobid> | index | setup | envcheck | shell
#   make view SITE=cc ARGS='--name rf_tmci --where "scenario==\'tmci\'" --by rf_freq_override_hz'; make pull-views SITE=cc
SITE ?= cc

deploy setup envcheck status index shell pull-views:
	tools/site.sh $(SITE) $@

submit:
	tools/site.sh $(SITE) submit $(OPTS) $(JOB) $(ARGS)

logs:
	tools/site.sh $(SITE) logs $(ID)

view:
	tools/site.sh $(SITE) view $(ARGS)

.PHONY: deploy setup envcheck status index shell pull-views submit logs view
