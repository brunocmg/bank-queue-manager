-- Reference data. Text stays in Portuguese: it is shown to bank staff and quotes Brazilian law.

-- The room used by a real branch (APP_MODE=branch).
INSERT INTO rooms (id) VALUES ('main') ON CONFLICT (id) DO NOTHING;

INSERT INTO priority_levels (id, name, description) VALUES
(0, 'Superprioridade', 'Pessoas com 80 anos ou mais (Lei 13.466/2017)'),
(1, 'Prioridade padrão', 'Idosos (60-79 anos), gestantes, lactantes, pessoas com crianças de colo, obesos, PCD (Lei 10.048/2000) e autistas (Lei 12.764/2012)'),
(2, 'Convencional', 'Clientes não enquadrados nas prioridades legais')
ON CONFLICT (id) DO NOTHING;

INSERT INTO priority_reasons (priority_level_id, description) VALUES
(0, 'Idoso 80+ anos (Lei 13.466/2017)'),
(1, 'Idoso 60-79 anos (Lei 10.048/2000)'),
(1, 'Gestante (Lei 10.048/2000)'),
(1, 'Lactante (Lei 10.048/2000)'),
(1, 'Pessoa com criança de colo (Lei 10.048/2000)'),
(1, 'Pessoa com deficiência - PCD (Lei 10.048/2000)'),
(1, 'Pessoa com obesidade (Lei 10.048/2000)'),
(1, 'Pessoa com Transtorno do Espectro Autista - TEA (Lei 12.764/2012)'),
(2, 'Atendimento Convencional')
ON CONFLICT (description) DO NOTHING;
