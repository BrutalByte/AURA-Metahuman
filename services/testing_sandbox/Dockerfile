# Base image for the TestingAgent sandbox environment.
# Contains Python and base testing libraries. Specific test dependencies are installed dynamically.

FROM python:3.10-slim-bookworm

# Install essential system packages if needed by common test dependencies (e.g., build tools)
# RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*

# Install base Python testing libraries
# Using --user flag installs into the user's site-packages, avoiding potential conflicts
# if running as non-root, but requires user context.
# Installing globally might be simpler if permissions allow. Let's install globally for simplicity here.
RUN pip install --no-cache-dir pytest pytest-mock

# Create a non-root user 'testuser' for running the tests inside the container
# Using standard user/group IDs (e.g., 1001) can sometimes help with volume permissions
RUN groupadd --gid 1001 testuser && \
    useradd --uid 1001 --gid 1001 --create-home --shell /bin/bash testuser

# Switch to the non-root user
USER testuser

# Set the working directory inside the user's home
WORKDIR /home/testuser/app

# Default command (can be overridden by TestingAgent when running the container)
# Runs pytest verbosely if no specific command/file is given.
CMD ["pytest", "-v"]