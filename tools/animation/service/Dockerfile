# Render-Dienst für die Animationen der Übungen (ADR 0118): Blender als Python-Paket (bpy) und ffmpeg, ohne Netz.
# Gebaut mit build.sh (baut zuerst das Rig aus Open Anatomy 3D, CC BY 4.0, und legt es in den Build-Kontext),
# ausgerollt per Digest über GYMPRINT_RENDERER_IMAGE (deploy/compose.yaml, Profil renderer).
ARG PYTHON_IMAGE=python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
FROM ${PYTHON_IMAGE}

ARG BPY_VERSION=5.3.1

RUN set -eux; \
    apt-get update; \
    apt-get upgrade -y --no-install-recommends; \
    # Bibliotheken, die bpy auch ohne Bildschirm lädt; ffmpeg mit libx264, libvpx und libwebp
    apt-get install -y --no-install-recommends ffmpeg libegl1 libgl1 libgomp1 libxrender1 libxi6 libxkbcommon0 \
        libsm6 libxfixes3 libxxf86vm1; \
    rm -rf /var/lib/apt/lists/*; \
    pip install --no-cache-dir "bpy==${BPY_VERSION}"; \
    useradd --uid 10002 --no-create-home --shell /usr/sbin/nologin renderer

COPY render.py haende.py exfile.py variante.py zuordnung.py zuordnung.json app-manifest.json /opt/animation/
COPY bewegungen/lib.py /opt/animation/bewegungen/
COPY uebungen/ /opt/animation/uebungen/
COPY service/renderer.py /opt/animation/service/
COPY rig_oa.blend rig_oa_info.json /opt/animation/

# Wurzeldateisystem schreibgeschützt: Blender schreibt Einstellungen und Zwischenbilder nur nach /tmp (tmpfs)
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 RIG=/opt/animation/rig_oa.blend QUEUE=/srv/queue MEDIA=/srv/exercise-media
USER 10002
ENTRYPOINT ["python3", "/opt/animation/service/renderer.py"]
