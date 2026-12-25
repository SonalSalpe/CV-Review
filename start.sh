#!/usr/bin/env sh
# Start CV Review.   ./start.sh          -> CPU
#                    ./start.sh --gpu    -> NVIDIA GPU
# Any other arguments are passed on to "docker compose up", e.g.  ./start.sh --gpu --force-recreate
set -e
cd "$(dirname "$0")"
FILES="-f docker-compose.yml"
if [ "$1" = "--gpu" ]; then
  FILES="$FILES -f docker-compose.gpu.yml"
  shift
  echo "Starting with GPU..."
else
  echo "Starting on CPU (use --gpu for the GPU)..."
fi
docker compose $FILES up -d --build "$@"
echo "Open http://localhost:8501   (first start downloads the models, see: docker compose logs -f models)"
