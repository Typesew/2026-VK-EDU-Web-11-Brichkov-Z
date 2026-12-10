# AskMe (ДЗ6) — образ для gunicorn
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv/askme/web-edu

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# код монтируется томом в docker-compose, поэтому COPY здесь не нужен
CMD ["gunicorn", "-c", "/srv/askme/gunicorn/gunicorn.conf.py"]
