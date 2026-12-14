FROM python:3.12-alpine

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy app
COPY . .

# Kök olmayan kullanıcı (konteyner ele geçirilse bile yetkisi sınırlı kalır)
RUN addgroup -g 1001 -S app && adduser -S -u 1001 -G app app \
    && mkdir -p static/uploads instance \
    && chown -R app:app /app

# gunicorn kontrol soketi HOME altına yazılır; /root yazılabilir değil
ENV HOME=/app

USER app

# Default port
EXPOSE 5000

# Run with gunicorn in production
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--timeout", "60", "app:app"]
