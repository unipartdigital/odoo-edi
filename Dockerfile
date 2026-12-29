FROM unipartdigital/udes-tester:20.0_4a0b6c1_20261211

# Packages
USER odoo
RUN pip3 install --user --no-cache-dir paramiko==5.1.0 ply==3.11 coverage==7.16.2
USER root

# The file patterns of the image's wrapper script match no files with this
# version of coverage, which fails the run once the tests have passed
RUN sed -i 's|\*addons/\${addon}/\*|${addonsdir}/${addon}/*|' /usr/local/bin/odoo-wrapper

# Add EDI modules
ADD addons /opt/odoo-addons

# Module tests: add the other modules as they are ported to Odoo 20
CMD ["--test-enable", "-i", "edi"]
