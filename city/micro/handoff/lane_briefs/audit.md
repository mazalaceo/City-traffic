# Lane "audit": independent hunt for mistakes in the measuring code
Folder you own: city/micro/audit/ (new). Everything else is READ ONLY: report bugs, do not repair them.
Twice, counting code gave wrong numbers (a car already inside the next junction was not counted; a queue length included cars that had started on that road).
Act as a sceptical outside reviewer of city/micro/checks, city/micro/learn, city/micro/network/junction_load, city/micro/network/working_v2/{control,loadtest,gates}.py and
city/micro/observe/measure. For every number they report: what does it claim, how is it computed, on which input would it be wrong?
Write small synthetic cases with an answer known by hand and compare. For each real bug: a minimal failing test marked xfail with the reason, file and line,
which published numbers could be affected, in which direction, and a suggested repair in words. Separate CONFIRMED (test shows it) from SUSPECTED.
Check especially: unfinished and never-inserted cars in averages; teleported cars counted twice; time slices at the edges; first and last cycle; unit mistakes; seeds
that are not matched between arms; a gate that passes when its input is empty or missing; cars on internal lanes; vehicles crossing several short roads in one step.
Finding nothing in a part is a result: say what you tried.
