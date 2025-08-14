@echo off
title AURA Startup
echo ========================================
echo           AURA STARTUP
echo ========================================
echo.
echo Stopping any existing containers...
docker-compose down 2>nul
echo.
echo Starting AURA services...
docker-compose up -d
echo.
echo ========================================
echo AURA is starting up!
echo.
echo Web Interface: http://localhost:8090
echo.
echo Commands:
echo   Check status: docker-compose ps
echo   View logs:    docker-compose logs
echo   Stop AURA:    docker-compose down
echo ========================================
echo.
pause
