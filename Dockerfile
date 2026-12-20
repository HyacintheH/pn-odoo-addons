# Base image pinned by digest, updated by Dependabot.
FROM odoo:19.0@sha256:0b0bac1f55c6d36fbad228601eba490ba7ac819d8e08eb8c25221675ebc10de7

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# Not /mnt/extra-addons: the base image declares it as a VOLUME, so Compose
# would keep serving the addons of a previous image after an upgrade.
COPY addons /opt/pn/addons

USER odoo
