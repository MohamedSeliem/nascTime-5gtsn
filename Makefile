.PHONY: all clean cleanall makefiles checkenvir tests smoke m2lib

# nascTime 2.0 -- supported build: OMNeT++ 6.5.0, INET 4.7.0, unmodified Simu5G 1.8.1.
#   make          build src/libnasctime.so: every v2 module (nasctime.tt, nasctime.m2). The legacy v1 nodes
#                 (src/nasctime/nodes) are kept in the tree but excluded from the build (they target Simu5G 1.5 and a
#                 Simu5G fork, and their NED does not load on 1.8.1).
#   make smoke    build, then run the representative v2 scenarios through bin/nasctime and check that traffic and
#                 time synchronisation actually crossed the bridge (bin/nasctime-smoke). `make tests` is the same.
#   make m2lib    the research-runner library src/nasctime/m2/libnasctime_m2.so (src/nasctime/m2/build.sh), built
#                 with this environment's OMNeT++ and INET. Only the frozen M2 research runners (simulations/m2/*.sh)
#                 use it; never load it together with libnasctime.

all: makefiles
	@cd src && $(MAKE)

tests: smoke

smoke: all
	@./bin/nasctime-smoke

clean: makefiles
	@cd src && $(MAKE) clean

cleanall: makefiles
	@cd src && $(MAKE) MODE=release clean
	@cd src && $(MAKE) MODE=debug clean
	@rm -f src/Makefile

# nascTime imports both INET and Simu5G. Their locations come from the
# INET_ROOT / SIMU5G_ROOT environment variables (exported by sourcing each
# project's own 'setenv'), exactly as Simu5G consumes INET_ROOT. There is no
# hardcoded sibling-directory default; override on the command line if needed:
#   make INET_ROOT=/path/to/inet SIMU5G_ROOT=/path/to/simu5g
checkenvir:
	@if [ -z "$(INET_ROOT)" ] || [ ! -d "$(INET_ROOT)/src" ]; then \
	echo; \
	echo '======================================================================='; \
	echo 'INET_ROOT is not set, or does not point to an INET tree.'; \
	echo 'Source INET'\''s setenv before building, or pass INET_ROOT=<path>.'; \
	echo '======================================================================='; \
	echo; \
	exit 1; \
	fi
	@if [ -z "$(SIMU5G_ROOT)" ] || [ ! -d "$(SIMU5G_ROOT)/src" ]; then \
	echo; \
	echo '======================================================================='; \
	echo 'SIMU5G_ROOT is not set, or does not point to a Simu5G tree.'; \
	echo 'Source Simu5G'\''s setenv before building, or pass SIMU5G_ROOT=<path>.'; \
	echo '======================================================================='; \
	echo; \
	exit 1; \
	fi

# Extract the makemake options from .oppbuildspec so the command-line build and
# the IDE build stay in sync (single source of truth). The IDE writes --meta:xxx
# options that opp_makemake does not accept on the command line, so translate
# --meta:export-include-path to -I. , add -f before --deep, and drop the rest.
MAKEMAKE_OPTIONS := $(shell sed -n 's/.*makemake-options\s*=\s*"\([^"]*\)".*/\1/p' .oppbuildspec | sed 's/--meta:export-include-path/-I./g' | sed 's/--deep/-f --deep/g' | sed 's/ --meta:[^ ]*//g')
# Add the options that pull in the INET and Simu5G dependencies.
MAKEMAKE_OPTIONS := $(MAKEMAKE_OPTIONS) -KINET_PROJ=$(INET_ROOT) -KSIMU5G_PROJ=$(SIMU5G_ROOT) -DINET_IMPORT -DSIMU5G_IMPORT -I. -I$$\(INET_PROJ\)/src -I$$\(SIMU5G_PROJ\)/src -L$$\(INET_PROJ\)/src -L$$\(SIMU5G_PROJ\)/src -lINET$$\(D\) -lsimu5g$$\(D\)
# nascTime 2.0: the legacy v1 nodes stay in the tree (history, reference) but are not compiled.
MAKEMAKE_OPTIONS := $(MAKEMAKE_OPTIONS) -Xnasctime/nodes

makefiles: checkenvir
	@$(info *** CREATING Makefile with:)
	@$(info opp_makemake $(MAKEMAKE_OPTIONS))
	@cd src && opp_makemake $(MAKEMAKE_OPTIONS)

# The research-runner library, built with the OMNeT++ and INET of this environment (never build.sh's own fallback
# paths). OMNETPP_ROOT defaults to the root of the OMNeT++ whose setenv was sourced.
OMNETPP_ROOT ?= $(__omnetpp_root_dir)
m2lib: checkenvir
	@if [ -z "$(OMNETPP_ROOT)" ] || [ ! -f "$(OMNETPP_ROOT)/setenv" ]; then \
	echo 'OMNETPP_ROOT is not set: source OMNeT++'\''s setenv first, or pass OMNETPP_ROOT=<path>.'; exit 1; fi
	@OMNETPP_ROOT=$(OMNETPP_ROOT) INET_ROOT=$(INET_ROOT) src/nasctime/m2/build.sh
