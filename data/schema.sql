CREATE TABLE dim_champion (
	champion VARCHAR(40) NOT NULL, 
	positions VARCHAR(40), 
	champ_class VARCHAR(16), 
	tags VARCHAR(60), 
	PRIMARY KEY (champion)
);

CREATE TABLE dim_league (
	league VARCHAR(32) NOT NULL, 
	level VARCHAR(16), 
	n_games INTEGER, 
	PRIMARY KEY (league)
);

CREATE TABLE dim_patch (
	patch VARCHAR(16) NOT NULL, 
	major INTEGER, 
	minor INTEGER, 
	patch_order INTEGER, 
	first_date TIMESTAMP WITHOUT TIME ZONE, 
	last_date TIMESTAMP WITHOUT TIME ZONE, 
	n_games INTEGER, 
	PRIMARY KEY (patch)
);

CREATE TABLE dim_player (
	playerid VARCHAR(64) NOT NULL, 
	playername VARCHAR(80), 
	main_position VARCHAR(8), 
	last_teamid VARCHAR(64), 
	last_league VARCHAR(32), 
	first_date TIMESTAMP WITHOUT TIME ZONE, 
	last_date TIMESTAMP WITHOUT TIME ZONE, 
	n_games INTEGER, 
	PRIMARY KEY (playerid)
);

CREATE TABLE dim_team (
	teamid VARCHAR(64) NOT NULL, 
	teamname VARCHAR(80), 
	last_league VARCHAR(32), 
	first_date TIMESTAMP WITHOUT TIME ZONE, 
	last_date TIMESTAMP WITHOUT TIME ZONE, 
	n_games INTEGER, 
	PRIMARY KEY (teamid)
);

CREATE TABLE fact_draft (
	gameid VARCHAR(64), 
	side VARCHAR(4), 
	teamid VARCHAR(64), 
	action VARCHAR(4), 
	seq INTEGER, 
	champion VARCHAR(40), 
	position VARCHAR(4)
);

CREATE INDEX ix_fact_draft_gameid ON fact_draft (gameid);

CREATE TABLE fact_game (
	gameid VARCHAR(64) NOT NULL, 
	source_file VARCHAR(120), 
	league VARCHAR(32), 
	year INTEGER, 
	split VARCHAR(32), 
	playoffs INTEGER, 
	date TIMESTAMP WITHOUT TIME ZONE, 
	game INTEGER, 
	patch VARCHAR(16), 
	gamelength FLOAT, 
	datacompleteness VARCHAR(16), 
	blue_teamid VARCHAR(64), 
	red_teamid VARCHAR(64), 
	blue_win INTEGER, 
	PRIMARY KEY (gameid)
);

CREATE INDEX ix_fact_game_date ON fact_game (date);

CREATE INDEX ix_fact_game_league ON fact_game (league);

CREATE INDEX ix_fact_game_source_file ON fact_game (source_file);

CREATE TABLE fact_player_game (
	gameid VARCHAR(64) NOT NULL, 
	side VARCHAR(4) NOT NULL, 
	position VARCHAR(4) NOT NULL, 
	playerid VARCHAR(64), 
	playername VARCHAR(80), 
	teamid VARCHAR(64), 
	champion VARCHAR(40), 
	result FLOAT, 
	kills FLOAT, 
	deaths FLOAT, 
	assists FLOAT, 
	teamkills FLOAT, 
	teamdeaths FLOAT, 
	firstbloodkill FLOAT, 
	firstbloodassist FLOAT, 
	firstbloodvictim FLOAT, 
	dpm FLOAT, 
	damageshare FLOAT, 
	damagetakenperminute FLOAT, 
	damagemitigatedperminute FLOAT, 
	wpm FLOAT, 
	wcpm FLOAT, 
	controlwardsbought FLOAT, 
	vspm FLOAT, 
	earned_gpm FLOAT, 
	earnedgoldshare FLOAT, 
	cspm FLOAT, 
	total_cs FLOAT, 
	goldat10 FLOAT, 
	xpat10 FLOAT, 
	csat10 FLOAT, 
	golddiffat10 FLOAT, 
	xpdiffat10 FLOAT, 
	csdiffat10 FLOAT, 
	killsat10 FLOAT, 
	assistsat10 FLOAT, 
	deathsat10 FLOAT, 
	goldat15 FLOAT, 
	xpat15 FLOAT, 
	csat15 FLOAT, 
	golddiffat15 FLOAT, 
	xpdiffat15 FLOAT, 
	csdiffat15 FLOAT, 
	killsat15 FLOAT, 
	assistsat15 FLOAT, 
	deathsat15 FLOAT, 
	goldat20 FLOAT, 
	xpat20 FLOAT, 
	csat20 FLOAT, 
	golddiffat20 FLOAT, 
	xpdiffat20 FLOAT, 
	csdiffat20 FLOAT, 
	killsat20 FLOAT, 
	assistsat20 FLOAT, 
	deathsat20 FLOAT, 
	goldat25 FLOAT, 
	xpat25 FLOAT, 
	csat25 FLOAT, 
	golddiffat25 FLOAT, 
	xpdiffat25 FLOAT, 
	csdiffat25 FLOAT, 
	killsat25 FLOAT, 
	assistsat25 FLOAT, 
	deathsat25 FLOAT, 
	PRIMARY KEY (gameid, side, position)
);

CREATE INDEX ix_fact_player_game_champion ON fact_player_game (champion);

CREATE INDEX ix_fact_player_game_playerid ON fact_player_game (playerid);

CREATE INDEX ix_fact_player_game_teamid ON fact_player_game (teamid);

CREATE TABLE fact_team_game (
	gameid VARCHAR(64) NOT NULL, 
	side VARCHAR(4) NOT NULL, 
	teamid VARCHAR(64), 
	teamname VARCHAR(80), 
	result FLOAT, 
	first_pick FLOAT, 
	kills FLOAT, 
	deaths FLOAT, 
	assists FLOAT, 
	ckpm FLOAT, 
	firstblood FLOAT, 
	firstdragon FLOAT, 
	dragons FLOAT, 
	opp_dragons FLOAT, 
	elders FLOAT, 
	opp_elders FLOAT, 
	firstherald FLOAT, 
	heralds FLOAT, 
	opp_heralds FLOAT, 
	void_grubs FLOAT, 
	opp_void_grubs FLOAT, 
	firstbaron FLOAT, 
	barons FLOAT, 
	opp_barons FLOAT, 
	firsttower FLOAT, 
	towers FLOAT, 
	opp_towers FLOAT, 
	firstmidtower FLOAT, 
	firsttothreetowers FLOAT, 
	turretplates FLOAT, 
	opp_turretplates FLOAT, 
	inhibitors FLOAT, 
	opp_inhibitors FLOAT, 
	dpm FLOAT, 
	vspm FLOAT, 
	wpm FLOAT, 
	wcpm FLOAT, 
	earned_gpm FLOAT, 
	cspm FLOAT, 
	goldat10 FLOAT, 
	xpat10 FLOAT, 
	csat10 FLOAT, 
	golddiffat10 FLOAT, 
	xpdiffat10 FLOAT, 
	csdiffat10 FLOAT, 
	killsat10 FLOAT, 
	deathsat10 FLOAT, 
	opp_killsat10 FLOAT, 
	goldat15 FLOAT, 
	xpat15 FLOAT, 
	csat15 FLOAT, 
	golddiffat15 FLOAT, 
	xpdiffat15 FLOAT, 
	csdiffat15 FLOAT, 
	killsat15 FLOAT, 
	deathsat15 FLOAT, 
	opp_killsat15 FLOAT, 
	goldat20 FLOAT, 
	xpat20 FLOAT, 
	csat20 FLOAT, 
	golddiffat20 FLOAT, 
	xpdiffat20 FLOAT, 
	csdiffat20 FLOAT, 
	killsat20 FLOAT, 
	deathsat20 FLOAT, 
	opp_killsat20 FLOAT, 
	goldat25 FLOAT, 
	xpat25 FLOAT, 
	csat25 FLOAT, 
	golddiffat25 FLOAT, 
	xpdiffat25 FLOAT, 
	csdiffat25 FLOAT, 
	killsat25 FLOAT, 
	deathsat25 FLOAT, 
	opp_killsat25 FLOAT, 
	PRIMARY KEY (gameid, side)
);

CREATE INDEX ix_fact_team_game_teamid ON fact_team_game (teamid);

CREATE TABLE feat_team_elo (
	gameid VARCHAR(64) NOT NULL, 
	teamid VARCHAR(64) NOT NULL, 
	side VARCHAR(4), 
	elo_pre FLOAT, 
	opp_elo_pre FLOAT, 
	expected FLOAT, 
	elo_post FLOAT, 
	PRIMARY KEY (gameid, teamid)
);

CREATE TABLE ingest_log (
	source_file VARCHAR(120) NOT NULL, 
	sha1 VARCHAR(40), 
	n_games INTEGER, 
	loaded_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (source_file)
);

CREATE TABLE player_alias (
	alias_norm VARCHAR(80), 
	alias_raw VARCHAR(80), 
	playerid VARCHAR(64), 
	teamid VARCHAR(64), 
	year INTEGER, 
	n_rows INTEGER, 
	source VARCHAR(16)
);

CREATE TABLE team_alias (
	alias_norm VARCHAR(80), 
	alias_raw VARCHAR(80), 
	teamid VARCHAR(64), 
	year INTEGER, 
	n_rows INTEGER, 
	source VARCHAR(16)
);
