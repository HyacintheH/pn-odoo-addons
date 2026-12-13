# Base image pinned by digest, updated by Dependabot.
FROM odoo:19.0@sha256:bbd1adfd309c51fe0f37bb5393cd7af7daf4b0618abffefea7809659a33d73a0

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# Not /mnt/extra-addons: the base image declares it as a VOLUME, so Compose
# would keep serving the addons of a previous image after an upgrade.
COPY addons /opt/pn/addons

USER odoo
