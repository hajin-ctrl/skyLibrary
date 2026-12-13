-- NOT RUN. Run after schema and reference seed only on disposable DB.
BEGIN;
SET LOCAL search_path = skylibrary, public;
DO $$
BEGIN
  IF (SELECT count(*) FROM roles) <> 5 THEN RAISE EXCEPTION 'roles seed mismatch'; END IF;
  IF (SELECT count(*) FROM education_grades) <> 5 THEN RAISE EXCEPTION 'grade seed mismatch'; END IF;
  IF EXISTS (SELECT 1 FROM published_content) THEN RAISE EXCEPTION 'public content must be empty'; END IF;
  IF EXISTS (SELECT 1 FROM public_rag_candidates) THEN RAISE EXCEPTION 'public RAG must be empty'; END IF;
  IF EXISTS (SELECT 1 FROM public_emergency_protocols) THEN RAISE EXCEPTION 'public emergency must be empty'; END IF;
  IF (SELECT count(*) FROM information_schema.tables WHERE table_schema='skylibrary' AND table_type='BASE TABLE') <> 79 THEN RAISE EXCEPTION 'table count mismatch'; END IF;
  BEGIN
    INSERT INTO users(username,email,display_name,password_hash) VALUES ('synthetic','synthetic@example.invalid','test','fixture-only');
    INSERT INTO users(username,email,display_name,password_hash) VALUES ('SYNTHETIC','other@example.invalid','test','fixture-only');
    RAISE EXCEPTION 'case insensitive unique failed';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;
  BEGIN
    INSERT INTO app_versions(version_code,version_name,min_supported_code,download_url,sha256) VALUES (1,'test',2,'https://example.invalid',decode(repeat('00',32),'hex'));
    RAISE EXCEPTION 'version check failed';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
END $$;
ROLLBACK;
