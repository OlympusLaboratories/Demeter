export const meta = {
  name: 'review-kludge',
  description: 'Adversarial swarm that finds accumulated kludge and proposes refactors',
  phases: [
    { title: 'Analyze' },
    { title: 'Patterns' },
    { title: 'Critique' },
  ],
}

// args = { scopeDescription, repoRoot, areas: [{name, paths, summary}], scale }
const scale = (args && args.scale) || 1
const VOTES = scale >= 3 ? 5 : 3
const areas = (args && args.areas) || []

if (!areas.length) {
  log('review-kludge: no feature areas provided — nothing to review')
  return { proposals: [], patterns: [], areas: [], raw: 0, consolidatedCount: 0, orphans: 0, unmaterialized: 0, synthesisFailed: false, skeptics: 0, underVoted: 0 }
}

const LENSES = [
  'Duplication: copy-pasted or near-identical logic across the area that should become one shared abstraction.',
  'Divergent patterns: the same concept implemented several different ways — identify the best emergent one and converge on it.',
  'Over-complexity: deep nesting, god functions/files, tangled control flow, needless indirection that can be flattened.',
  'Dead / vestigial code: unused params, dead branches, flags and scaffolding left over from removed or changed features.',
  'Leaky or wrong abstractions: wrong layering, modules reaching across boundaries, abstractions that leak their internals.',
  'AI-slop signatures: redundant restating comments, defensive checks that can never fire, boilerplate that should be shared or generated, inconsistent naming.',
  'Config / flag sprawl: proliferating options, feature flags, or env toggles that could be consolidated or retired.',
]

const EMPHASES = [
  { key: 'dead-code', text: 'Grep rigor on dead code. Where a proposal calls something unused, vestigial or unreachable, prove it with your own search before you accept it. The usual miss is a caller behind a test helper, a string-keyed lookup, a reflective call, or another copy of the same file elsewhere in the tree.' },
  { key: 'payoff', text: 'Effort against payoff. Weigh the churn, the review burden and the regression risk against what the change actually buys. A restructure that nets ten fewer lines has not earned a reviewer reading it.' },
  { key: 'layering', text: 'Layering and correctness. Whether the proposed shape puts the logic at the right level, and whether it quietly alters error handling, ordering, or who owns a piece of state.' },
  { key: 'convention', text: 'Whole-codebase convention. Whether the ideal_pattern is genuinely what this codebase is converging toward, or an invention imported from elsewhere. What already exists here wins.' },
  { key: 'behavior', text: 'Behavior preservation. Hunt the proposals that cannot be done without changing what callers observe and do not say so. A refactor whose risk is understated is worse than one that is honestly risky.' },
]

const CATEGORY_ENUM = ['duplication', 'inconsistent-pattern', 'over-complex', 'dead-code', 'leaky-abstraction', 'ai-slop', 'layering', 'config-sprawl', 'other']
const IMPACT_ENUM = ['critical', 'high', 'medium', 'low']
const RISK_ENUM = ['low', 'medium', 'high']
const EFFORT_ENUM = ['small', 'medium', 'large']

const PROPOSAL_ITEM = {
  type: 'object',
  properties: {
    title: { type: 'string' },
    area: { type: 'string' },
    category: { type: 'string', enum: CATEGORY_ENUM },
    locations: { type: 'array', items: { type: 'string' } },
    problem: { type: 'string' },
    ideal_pattern: { type: 'string' },
    refactor: { type: 'string' },
    impact: { type: 'string', enum: IMPACT_ENUM },
    risk: { type: 'string', enum: RISK_ENUM },
    effort: { type: 'string', enum: EFFORT_ENUM },
  },
  required: ['title', 'area', 'category', 'locations', 'problem', 'ideal_pattern', 'refactor', 'impact', 'risk', 'effort'],
  additionalProperties: false,
}

const PROPOSALS_SCHEMA = {
  type: 'object',
  properties: { proposals: { type: 'array', items: PROPOSAL_ITEM } },
  required: ['proposals'],
  additionalProperties: false,
}

const SYNTHESIS_SCHEMA = {
  type: 'object',
  properties: {
    patterns: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          name: { type: 'string' },
          description: { type: 'string' },
          where_diverges: { type: 'string' },
        },
        required: ['name', 'description', 'where_diverges'],
        additionalProperties: false,
      },
    },
    consolidated: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          ref_ids: { type: 'array', items: { type: 'string' } },
          title: { type: 'string' },
          area: { type: 'string' },
          category: { type: 'string', enum: CATEGORY_ENUM },
          locations: { type: 'array', items: { type: 'string' } },
          problem: { type: 'string' },
          ideal_pattern: { type: 'string' },
          refactor: { type: 'string' },
          impact: { type: 'string', enum: IMPACT_ENUM },
          risk: { type: 'string', enum: RISK_ENUM },
          effort: { type: 'string', enum: EFFORT_ENUM },
        },
        required: ['ref_ids'],
        additionalProperties: false,
      },
    },
  },
  required: ['patterns', 'consolidated'],
  additionalProperties: false,
}

const CRITIQUE_SCHEMA = {
  type: 'object',
  properties: {
    votes: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          keep: { type: 'boolean' },
          reason: { type: 'string' },
        },
        required: ['id', 'keep', 'reason'],
        additionalProperties: false,
      },
    },
  },
  required: ['votes'],
  additionalProperties: false,
}

const lensText = LENSES.map((l) => `- ${l}`).join('\n')
const kludgeTree = (args && args.repoRoot) || 'the checkout under review'
const writeRule = `THE TREE YOU ARE READING IS READ-ONLY:\n- Create, edit or delete NOTHING under ${kludgeTree}. You are proposing refactors, not performing them: do NOT apply one to find out whether it works, and do NOT leave a half-applied edit behind. The proposal is the deliverable.\n- Several other agents are reading that same tree while you work, so an edit there is not yours to restore — a sibling reads your change and proposes a refactor of it, and your restore races theirs. ${kludgeTree} must be byte-identical when you finish, with a clean \`git status\`.\n- Mutation never happens in place. If you genuinely need to write something — a scratch note, a copy to try an edit against — put it in a scratch directory of your own (\`mktemp -d\`) and work there.\n- If you call the advisor tool, make your next tool call Bash with the command \`true\` and a description of up to 1,000 characters that begins exactly with \`Advisor said:\` and restates its advice and its reasons. Only you can read that reply.`

// Stage 1 (barrier): analyze each feature area for accumulated kludge + local refactor proposals.
const perArea = await parallel(areas.map((a) => () =>
  agent(
    `You are one reviewer in an adversarial refactoring swarm. Analyze the CURRENT code of the feature area "${a.name}" for accumulated kludge and AI-slop, and propose concrete refactors.\n\nArea paths: ${a.paths}\nWhat recently landed here: ${a.summary}\nOverall review scope: ${args.scopeDescription}\n\nRead the actual code with Read/Grep/Glob — do not guess. Look for:\n${lensText}\n\nFor each proposal give: a short title, the area, a category, the specific locations (file:line), the problem (what the kludge is and why it hurts maintenance), the ideal_pattern to move toward (prefer a pattern already emerging elsewhere in THIS codebase over inventing a new one), a concrete refactor (the steps), and impact / risk / effort ratings.\n\nPropose refactors that make the code genuinely simpler and preserve behavior. Do NOT propose churn-for-churn, speculative generality, or new abstractions the code doesn't yet need. If the area is already clean, return an empty list.\n\n${writeRule}`,
    { label: `analyze:${a.name}`, phase: 'Analyze', schema: PROPOSALS_SCHEMA, model: 'sonnet' }
  ).then((r) => ({ area: a.name, proposals: (r && r.proposals) || [] }))
))

const rawProposals = perArea.filter(Boolean).flatMap((x) =>
  x.proposals.map((p) => ({ ...p, area: p.area || x.area }))
)

if (!rawProposals.length) {
  log('review-kludge: no kludge surfaced across the reviewed areas')
  return { proposals: [], patterns: [], areas: areas.map((a) => a.name), raw: 0, consolidatedCount: 0, orphans: 0, unmaterialized: 0, synthesisFailed: false, skeptics: 0, underVoted: 0 }
}

const rawIndexed = rawProposals.map((p, i) => ({ ...p, raw_id: `R${String(i + 1).padStart(3, '0')}` }))
const byRaw = new Map(rawIndexed.map((p) => [p.raw_id, p]))

// Stage 2 (barrier — needs ALL areas): distill emergent patterns + cross-cutting refactors, dedupe.
log(`review-kludge: synthesizing ${rawIndexed.length} observations from ${areas.length} areas — Patterns is one long turn with no intermediate output`)

const synthesis = await agent(
  `You are the architecture synthesizer for a refactoring swarm. Below are ${rawIndexed.length} kludge observations gathered independently from every feature area of: ${args.scopeDescription}. Each carries a raw_id.\n\nDo two things:\n\n1. patterns — describe the IDEAL PATTERNS that have emerged across these features: the conventions the codebase is converging toward, and where current code diverges from them. Aim for 5-10 patterns.\n\n2. consolidated — the consolidated proposal list, expressed by REFERENCE so you never retype a proposal body. Every entry is an object with ref_ids plus only the fields you want to change:\n   - PASSTHROUGH (the common case): {"ref_ids": ["R007"]} and nothing else. The proposal is carried through verbatim. Do not restate its fields.\n   - MERGE (two or more areas raised the same thing): {"ref_ids": ["R007","R041","R088"], "title": "...", "problem": "...", "ideal_pattern": "...", "refactor": "...", "impact": "...", "risk": "...", "effort": "...", "area": "cross-cutting"}. Supply only the fields that need rewriting for the merged scope; locations are unioned automatically if you omit them.\n   - NEW cross-cutting proposal that no single-area reviewer could see: {"ref_ids": [], ...all fields...}.\n\nEVERY raw_id must appear in exactly one entry's ref_ids. Any id you omit will be appended as a passthrough anyway, so omitting one buys you nothing — reference it.\n\nDo not invent problems to pad the list. Prefer converging on patterns that already exist in the codebase over introducing novel architecture.\n\n${writeRule}\n\nObservations (JSON):\n${JSON.stringify(rawIndexed)}`,
  { label: 'synthesize-patterns', phase: 'Patterns', schema: SYNTHESIS_SCHEMA, model: 'opus' }
)

const patterns = (synthesis && synthesis.patterns) || []

function materialize(entry) {
  const refs = (entry.ref_ids || []).map((id) => byRaw.get(id)).filter(Boolean)
  const base = refs[0] || {}
  const locations = (entry.locations && entry.locations.length)
    ? entry.locations
    : Array.from(new Set(refs.flatMap((r) => r.locations || [])))
  const areaLabel = entry.area
    || (refs.length > 1 ? Array.from(new Set(refs.map((r) => r.area))).join(' + ') : base.area)
    || 'cross-cutting'
  const out = {
    title: entry.title || base.title,
    area: areaLabel,
    category: entry.category || base.category || 'other',
    locations: locations.length ? locations : ['(no location given)'],
    problem: entry.problem || base.problem,
    ideal_pattern: entry.ideal_pattern || base.ideal_pattern || '(not stated)',
    refactor: entry.refactor || base.refactor,
    impact: entry.impact || base.impact || 'medium',
    risk: entry.risk || base.risk || 'medium',
    effort: entry.effort || base.effort || 'medium',
    merged_from: refs.map((r) => r.raw_id),
  }
  return (out.title && out.problem && out.refactor) ? out : null
}

const entries = (synthesis && synthesis.consolidated) || []
const materialized = entries.map(materialize).filter(Boolean)
const unmaterialized = entries.length - materialized.length
const covered = new Set(materialized.flatMap((p) => p.merged_from))
const orphans = rawIndexed.filter((p) => !covered.has(p.raw_id)).map((p) => ({ ...p, merged_from: [p.raw_id] }))
const synthesisFailed = !materialized.length
const consolidated = synthesisFailed
  ? rawIndexed.map((p) => ({ ...p, merged_from: [p.raw_id] }))
  : materialized.concat(orphans)

const withIds = consolidated.map((p, i) => ({ ...p, id: `P${String(i + 1).padStart(2, '0')}` }))

const proposalText = withIds.map((p) => [
  `${p.id} — ${p.title}`,
  `area: ${p.area} | category: ${p.category} | impact: ${p.impact} | risk: ${p.risk} | effort: ${p.effort}`,
  `locations: ${(p.locations || []).join(', ')}`,
  `problem: ${p.problem}`,
  `ideal pattern: ${p.ideal_pattern}`,
  `refactor: ${p.refactor}`,
].join('\n')).join('\n\n')

// Stage 3 (parallel): one skeptic per emphasis, each voting on every consolidated proposal.
const ballots = await parallel(Array.from({ length: VOTES }, (_unused, i) => () => {
  const emphasis = EMPHASES[i % EMPHASES.length]
  return agent(
    `You are skeptic #${i + 1} of ${VOTES} on a refactor-critique panel, and you hold the WHOLE consolidated proposal list at once. Vote keep/drop on EVERY proposal below. Default to keep=false unless a proposal clearly earns its place.\n\nYour emphasis — apply it on top of the shared bar, do not substitute it for the bar:\n${emphasis.text}\n\nShared bar. Inspect the real code with Read/Grep before judging; these proposals were written by other agents and may be wrong about the code. Set keep=false if ANY of these hold: it does not actually reduce complexity; it changes observable behavior without the proposal acknowledging it; it is over-engineering / premature abstraction / speculative generality; the churn and risk outweigh the benefit; or it contradicts a pattern the codebase already follows. Set keep=true only if it is a real simplification, behavior-preserving (or with risk honestly scoped), and worth doing.\n\nBecause you hold every proposal at once, you can see what a reviewer judging one in isolation cannot: two proposals that contradict each other, that would collide in the same file, or that are the same refactor described twice. When that is why you drop one, name the other proposal's id in your reason.\n\nThere are ${withIds.length} proposals, so you have a hard output budget: keep every reason under 25 words, and spend your reading time on the proposals you are least sure about. Return exactly one vote for each of the ${withIds.length} ids below — no omissions, no duplicates, and no ids that are not listed. Completing the ballot matters more than elaborating any single reason.\n\n${writeRule}\n\n${proposalText}\n\nScope: ${args.scopeDescription}`,
    { label: `critique:${emphasis.key}`, phase: 'Critique', schema: CRITIQUE_SCHEMA, model: 'sonnet' }
  )
}))

const panel = ballots.filter(Boolean).map((b) => {
  const byId = new Map()
  for (const v of (b.votes || [])) {
    if (v && typeof v.id === 'string' && !byId.has(v.id)) byId.set(v.id, v)
  }
  return byId
})

const judged = withIds.map((p) => {
  const cast = panel.map((b) => b.get(p.id)).filter(Boolean)
  const keeps = cast.filter((v) => v.keep).length
  return {
    ...p,
    kept: cast.length > 0 && keeps > cast.length / 2,
    votes_keep: keeps,
    votes_total: cast.length,
    concerns: cast.filter((v) => !v.keep).map((v) => v.reason).slice(0, 3),
  }
})

const underVoted = judged.filter((p) => p.votes_total < panel.length).length

// Rank survivors: highest impact first, then lowest risk, then lowest effort.
const IMP = { critical: 0, high: 1, medium: 2, low: 3 }
const RISK = { low: 0, medium: 1, high: 2 }
const EFF = { small: 0, medium: 1, large: 2 }
const survivors = judged.filter((p) => p.kept)
  .sort((a, b) => (IMP[a.impact] - IMP[b.impact]) || (RISK[a.risk] - RISK[b.risk]) || (EFF[a.effort] - EFF[b.effort]))

log(`review-kludge: ${areas.length} areas, ${rawProposals.length} raw -> ${withIds.length} consolidated -> ${survivors.length} survived a ${panel.length}-skeptic panel${orphans.length && !synthesisFailed ? `; ${orphans.length} raw proposal(s) the synthesizer omitted were carried through` : ''}${unmaterialized ? `; ${unmaterialized} consolidated entr(ies) lacked a title, problem or refactor and were dropped` : ''}${underVoted ? `; ${underVoted} proposal(s) drew fewer than ${panel.length} votes` : ''}${synthesisFailed ? `; SYNTHESIS FAILED — the raw list was used un-merged and ${patterns.length} pattern(s) came back` : ''}`)

return {
  proposals: survivors,
  patterns,
  areas: areas.map((a) => a.name),
  raw: rawProposals.length,
  consolidatedCount: withIds.length,
  orphans: synthesisFailed ? 0 : orphans.length,
  unmaterialized,
  synthesisFailed,
  skeptics: panel.length,
  underVoted,
}
