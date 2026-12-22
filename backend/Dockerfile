FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DB_PATH=/data/charity.sqlite3
COPY app.py test_app.py ./
EXPOSE 5000
CMD ["python", "app.py"]
