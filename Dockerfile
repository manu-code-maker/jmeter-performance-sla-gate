# Lightweight Docker Image for Apache JMeter Non-GUI Load Testing
FROM eclipse-temurin:17-jre-alpine

LABEL maintainer="Manuel Morales Calderón <manumorales16@gmail.com>"
LABEL description="Production Non-GUI Apache JMeter Test Execution Container"

ARG JMETER_VERSION="5.6.3"
ENV JMETER_HOME="/opt/apache-jmeter-${JMETER_VERSION}"
ENV PATH="${JMETER_HOME}/bin:${PATH}"

# Install curl, bash, python3 for post-execution SLA analysis
RUN apk update && \
    apk add --no-cache curl bash python3 ca-certificates fontconfig && \
    mkdir -p /opt && \
    curl -sSL "https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-${JMETER_VERSION}.tgz" | tar -xz -C /opt && \
    rm -rf /var/cache/apk/*

WORKDIR /workspace

# Default command runs headless non-GUI check
ENTRYPOINT ["jmeter"]
CMD ["-v"]
