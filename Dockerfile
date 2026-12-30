FROM python:3.12.7-slim-bookworm
WORKDIR /workspace
COPY workspace/ /workspace/
COPY instruction.md /workspace/instruction.md
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-m", "streamforge", "17141"]
