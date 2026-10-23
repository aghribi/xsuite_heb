# Laptop entry points. SITE is one of sites/*.env (default cc).
#   make deploy SITE=jeanzay
#   make submit SITE=cc JOB=code/submit_tmci.sh ARGS="INTENSITY=5e10 WAKE=1" OPTS=--test
#   make status | logs ID=<jobid> | index | setup | shell
SITE ?= cc

deploy setup status index shell:
	tools/site.sh $(SITE) $@

submit:
	tools/site.sh $(SITE) submit $(OPTS) $(JOB) $(ARGS)

logs:
	tools/site.sh $(SITE) logs $(ID)

.PHONY: deploy setup status index shell submit logs
