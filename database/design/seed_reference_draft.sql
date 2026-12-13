BEGIN;
SET LOCAL search_path=skylibrary,public;
INSERT INTO roles(code,description) VALUES ('USER','일반'),('CONTENT_EDITOR','편집'),('CONTENT_REVIEWER','검수'),('ADMIN','운영'),('SUPER_ADMIN','권한 관리') ON CONFLICT DO NOTHING;
INSERT INTO education_grades(code,label,sort_order) VALUES ('E12','초등 1~2',1),('E34','초등 3~4',2),('E56','초등 5~6',3),('M','중등',4),('H','고등',5) ON CONFLICT DO NOTHING;
COMMIT;
