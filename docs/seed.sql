INSERT INTO clients (name, email, phone) VALUES ('ООО «Вектор»','info@vector.example','+7 900 000-00-01');
INSERT INTO tasks (title, description, status, priority, client_id)
VALUES ('Подготовить предложение','Составить коммерческое предложение','new','high',last_insert_rowid());
INSERT INTO clients (name, email, phone) VALUES ('ИП Смирнова','hello@smirnova.example','+7 900 000-00-02');
INSERT INTO tasks (title, description, status, priority, client_id)
VALUES ('Связаться с клиентом','Уточнить требования','in_progress','medium',last_insert_rowid());
