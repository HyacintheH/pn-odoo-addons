# Base image pinned by digest, updated by Dependabot.
FROM odoo:20.0@sha256:d6055b1c76fab523e9e441c8ce89d8392c634a18f28f604ad4b4d89c9dcff11b

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# Not /mnt/extra-addons: the base image declares it as a VOLUME, so Compose
# would keep serving the addons of a previous image after an upgrade.
COPY addons /opt/pn/addons

USER odoo
