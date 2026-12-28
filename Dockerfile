FROM python:3.12.7-slim-bookworm
WORKDIR /workspace
COPY workspace/ /workspace/
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-m", "streamforge", "17141"]
