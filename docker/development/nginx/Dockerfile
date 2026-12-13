FROM nginx:bookworm

RUN apt update
RUN apt upgrade -y

RUN mkdir -p /etc/nginx/ssl

# Copy ssl configs to temp dir and strip .local extension
COPY ./docker/development/nginx/*-ssl.conf.local /tmp/
RUN for f in /tmp/*-ssl.conf.local; do mv "$f" "${f%.local}"; done

# Generate the key and cert (valid for 1 year)
RUN openssl req -x509 -nodes -days 365 -newkey rsa:4096 -keyout /etc/nginx/ssl/wryspy.key -out /etc/nginx/ssl/wryspy.crt -config /tmp/wryspy-ssl.conf

COPY ./docker/development/nginx/nginx.conf.local /etc/nginx/conf.d/nginx.conf
