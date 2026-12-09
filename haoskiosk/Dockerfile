################################################################################
# Add-on: HAOS Kiosk Display (haoskiosk)
# File: Dockerfile
# Version: 1.4.0
# Copyright Jeff Kosowsky
# Date: April 2026
# Modified by mvso, December 2026: security hardening (see README "Based on HAOS-kiosk")
################################################################################

ARG BUILD_FROM=ghcr.io/home-assistant/base:latest
FROM $BUILD_FROM

ARG BUILD_VERSION
ARG BUILD_ARCH
ENV ADDON_VERSION=${BUILD_VERSION}

#===============================================================================
##### Install X, Browser and all necessary dependencies
RUN apk update && apk add --no-cache \
## Xserver and graphics
     xorg-server \
     xf86-video-modesetting \
     mesa-dri-gallium \
     mesa-egl \
     mesa-gles \
     libdrm \
### X utils
     xdotool \
     xinput \
     xrandr \
     xset \
#     xev \
     libxkbcommon \
     setxkbmap \
### Input, udev
     xf86-input-libinput \
     xf86-input-evdev \
     libinput \
#     libinput-tools \
     udev \
     libinput-udev \
     libevdev \
     evtest \
### Window, mouse, keyboard management
     openbox \
     onboard \
     unclutter-xfixes \
     xterm \
     ttf-dejavu \
### Linux utils
     bash \
     util-linux \
     patch \
     scrot \
### Full Timezone info
     icu-data-full \
### Python libraries
#    py3-pip \
    py3-aiohttp \
    py3-xlib \
### Sound
     pulseaudio-utils \
#     alsa-utils alsa-plugins-pulse \
### Video
#     gstreamer-tools \
#     gst-libav \
### VNC (for debugging) - run: x11vnc -display :0 -forever & \
      x11vnc \
# Browser
#    luakit \
   && apk add --no-cache --repository=https://dl-cdn.alpinelinux.org/alpine/v3.21/community luakit=2.3.6-r0 \
   && rm -rf /var/cache/apk/*

#===============================================================================

##### Set the display variable
ENV DISPLAY=:0

##### Copy over 'xorg.conf.default' and lua 'userconf.lua' file
COPY xorg.conf.default /etc/X11/
COPY userconf.lua /root/.config/luakit/
COPY translations/*.yaml /translations/

COPY run.sh ha_console.sh ha_console_shell.sh winctl.py /
RUN chmod a+x /run.sh /ha_console.sh /ha_console_shell.sh /winctl.py

##### Home Assistant CLI ('ha') for the split screen HA console (Ctrl+Alt+c)
# Pinned versions with SHA-256 checksums (newer versions have no 32-bit builds)
RUN set -e; \
    case "${BUILD_ARCH}" in \
      amd64)   CLI_VERSION=6.1.1;  CLI_SHA256=15abe91b943025a0625e2d1cef3b38d04249e4d27dc00a315db3098c05f9533e ;; \
      aarch64) CLI_VERSION=6.1.1;  CLI_SHA256=750115a682e84445573461e3c6b6291fbf7076afd762361ee94a4317f4024ce5 ;; \
      armhf)   CLI_VERSION=4.46.0; CLI_SHA256=49751198a80cc6f06797395f938f3fab803fbed6595c2cd4145f69172ff60d0e ;; \
      armv7)   CLI_VERSION=4.46.0; CLI_SHA256=d7f08e80a5247c963aa58fd9ec601e88adced61195e641836986c82a435b1a0a ;; \
      i386)    CLI_VERSION=4.46.0; CLI_SHA256=81975ca88bdd48708d531b17a6da43be678da7276c6d5004a6afb90d0cea4c6e ;; \
      *) echo "Unsupported BUILD_ARCH: '${BUILD_ARCH}'"; exit 1 ;; \
    esac; \
    curl -fsSL -o /usr/bin/ha "https://github.com/home-assistant/cli/releases/download/${CLI_VERSION}/ha_${BUILD_ARCH}"; \
    echo "${CLI_SHA256}  /usr/bin/ha" | sha256sum -c -; \
    chmod a+x /usr/bin/ha

COPY mouse_touch_inputs.py gesture_commands.json /
COPY rest_server.py command_security.py /

#### Patches
# Need to patch 'unique_instance.lua' so that new instance urls overwrite active url rather than add new tab
COPY unique_instance.patch /usr/share/luakit/lib
RUN patch -p2 /usr/share/luakit/lib/unique_instance.lua < /usr/share/luakit/lib/unique_instance.patch

CMD ["/run.sh"]
