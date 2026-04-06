#!/bin/sh
echo "Startup Success"
echo "Frontend (LRC Player): http://localhost:3000"
exec nginx -g "daemon off;"
