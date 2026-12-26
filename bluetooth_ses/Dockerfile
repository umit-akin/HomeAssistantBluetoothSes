ARG BUILD_FROM=ghcr.io/home-assistant/base:3.23
FROM ${BUILD_FROM}

RUN apk add --no-cache python3 py3-pip pulseaudio-utils

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages --only-binary=:all: \
        -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY rootfs /
RUN chmod a+x /etc/services.d/btses/run

LABEL \
    org.opencontainers.image.title="Bluetooth Ses" \
    org.opencontainers.image.description="Home Assistant OS için Bluetooth ses yöneticisi" \
    org.opencontainers.image.source="https://github.com/umit-akin/HomeAssistantBluetoothSes" \
    org.opencontainers.image.licenses="MIT"
