export const meta = {
  name: 'softprint-readers',
  description: 'Fresh subagents each read one page, at most W at the same moment',
  phases: [{ title: 'Read' }],
}
// args: { W, groups: [{ dir, task, letter, runs: [from, to], model, effort }] }
// Every reader of a group gets the same words. Only the folder number differs, and it says nothing.
const a = typeof args === 'string' ? JSON.parse(args) : args
const name = (g, i) => g.letter + String(i).padStart(3, '0')
const jobs = a.groups.flatMap(g => Array.from({ length: g.runs[1] - g.runs[0] + 1 },
  (_, i) => ({ ...g, run: name(g, g.runs[0] + i), turn: i })))
jobs.sort((x, y) => x.turn - y.turn)  // the groups take turns, so an early stop cuts all alike
const out = jobs.map(() => null)
let next = 0
await parallel(Array.from({ length: a.W }, () => async () => {
  while (next < jobs.length) {
    const k = next++, job = jobs[k]
    const options = { label: job.run, phase: 'Read', effort: job.effort || 'low' }
    if (job.model) options.model = job.model
    for (let t = 0; t < 3 && out[k] == null; t++)
      out[k] = await agent(job.task.replaceAll('{folder}', `${job.dir}/${job.run}`), options).catch(() => null)
  }
}))
return { asked: jobs.length, answered: out.filter(Boolean).length, empty: jobs.filter((_, i) => !out[i]).map(j => `${j.dir.split('/').pop()}/${j.run}`) }
