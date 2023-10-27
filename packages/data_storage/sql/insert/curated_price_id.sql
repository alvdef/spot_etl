INSERT INTO price_retrieval (price_id, retrieval_timestamp) 
VALUES (%s, %s AT TIME ZONE 'UTC')
ON CONFLICT (price_id, retrieval_timestamp) DO NOTHING;
