-- A copy of the database must neither write nor publish anything.
DELETE FROM ir_config_parameter
 WHERE key IN ('pn_content.gemini_api_key', 'pn_content.buffer_api_key');
UPDATE pn_social_post
   SET state = 'draft'
 WHERE state IN ('queued', 'sending');
