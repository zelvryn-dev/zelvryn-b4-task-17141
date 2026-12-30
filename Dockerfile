FROM python:3.12.7-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /workspace
COPY requirements.lock /workspace/requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
COPY workspace/ /workspace/
COPY db/init/ /workspace/db/init/
COPY fixtures/ /workspace/fixtures/
COPY instruction.md /workspace/instruction.md
CMD ["python3", "-m", "streamforge", "serve"]
