CREATE TABLE teams (id PRIMARY KEY, name);
CREATE TABLE players (id PRIMARY KEY, team_id REFERENCES teams(id), nick);
