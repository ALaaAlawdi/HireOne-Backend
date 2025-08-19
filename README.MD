RUN Celery 
celery -A ageently beat --loglevel=info
celery -A ageently worker --loglevel=info --pool=solo

celery -A authapi worker --loglevel=info --pool=solo


celery -A authapi beat --loglevel=info
celery -A authapi worker --loglevel=info --pool=solo


docker run -d --name my_postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=postgres -p 5432:5432 postgres
docker ps
psql -h localhost -U postgres -d postgres

docker exec -it my_postgres psql -U postgres -d postgres
psql -h localhost -U postgres -d postgres