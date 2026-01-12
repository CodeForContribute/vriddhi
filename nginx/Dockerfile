# Tensor Portfolio - Nginx Docker Image
FROM nginx:1.25-alpine

# Install certbot for Let's Encrypt
RUN apk add --no-cache certbot certbot-nginx

# Create directories
RUN mkdir -p /var/www/certbot /etc/nginx/ssl

# Copy configuration
COPY nginx.conf /etc/nginx/nginx.conf

# Create self-signed certificate for initial startup
RUN openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout /etc/nginx/ssl/privkey.pem \
    -out /etc/nginx/ssl/fullchain.pem \
    -subj "/CN=localhost" && \
    cp /etc/nginx/ssl/fullchain.pem /etc/nginx/ssl/chain.pem

# Expose ports
EXPOSE 80 443

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/health || exit 1

CMD ["nginx", "-g", "daemon off;"]
