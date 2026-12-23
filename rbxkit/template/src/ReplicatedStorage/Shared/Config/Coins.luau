--!strict
-- The numbers of the collecting game. Change them here, nowhere else.
return table.freeze({
	reach = 16, -- studs between player and coin that the server still believes; a slow connection is always a little behind
	pays = 1, -- money for a coin
	bonus = 10, -- money for lighting the light, 5 more for a new best time
	record = 5,
	burns = 25, -- seconds the light burns for everybody on the server
})
