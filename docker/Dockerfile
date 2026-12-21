FROM python:3.11-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libportaudio2 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir mediapipe==0.10.21 numpy==1.26.4 opencv-contrib-python==4.11.0.86
ADD --checksum=sha256:fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1 https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task /app/assets/hand.task
RUN chmod 444 assets/hand.task
COPY hand_control/ ./hand_control/
ENV MPLCONFIGDIR=/tmp/mpl
USER 10001
ENTRYPOINT ["python", "-u", "-m", "hand_control.tracking.worker"]
