
# Use Python base image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Copy project files
COPY . .

# Configure application
ENV HOST=0.0.0.0
ENV PORT=8000

# Expose application port
EXPOSE 8000

# Start the application
CMD ["python", "app.py"]
