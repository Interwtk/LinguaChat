// Free-chat recommendations only. Each row pairs a prerequisite with a transfer
// goal. ES beyond A1 uses provisional identifiers, never episode or unlock keys.
// Only original prompts are included here, so no lesson chunk is imported.
const paths = {
  A1: [
    ['talk_about_work_or_study', 'talk_about_life', 'Describe a fictional job.', 'Describe un trabajo imaginario.'],
    ['ask_about_work_or_study', 'ask_about_life', 'Ask a new colleague about their work.', 'Pregunta a un compañero nuevo en qué trabaja.'],
  ],
  A2: [
    ['talk_about_what_you_did', 'contar_ayer', 'Say what you did yesterday.', 'Cuenta qué hiciste ayer.'],
    ['narrate_a_sequence_of_past_events', 'ordenar_sucesos', 'Link three events from yesterday in order.', 'Enlaza tres sucesos de ayer en orden.'],
  ],
  B1: [
    ['give_an_opinion', 'opinar', 'Explain why you prefer a train or a bus.', 'Explica por qué prefieres el tren o el autobús.'],
    ['compare_options_with_reasons', 'comparar_opciones', 'Compare the cost and comfort of both options.', 'Compara el precio y la comodidad de ambas opciones.'],
  ],
  B2: [
    ['develop_and_defend_opinion', 'defender_opinion', 'Defend a four-day workweek with an example.', 'Defiende la semana laboral de cuatro días con un ejemplo.'],
    ['concede_a_point_and_counter', 'rebatir', 'Acknowledge a scheduling problem and offer a rebuttal.', 'Reconoce una dificultad de horarios y ofrece un contraargumento.'],
  ],
  C1: [
    ['develop_a_structured_argument', 'argumentar', 'Build a case for free transit using two distinct reasons.', 'Argumenta a favor del transporte gratuito con dos razones distintas.'],
    ['qualify_a_claim_precisely', 'matizar', 'Specify when your transit proposal would fail and qualify your claim.', 'Delimita cuándo fallaría tu propuesta de transporte y matiza tu conclusión.'],
  ],
  C2: [
    ['synthesize_multiple_viewpoints', 'sintetizar', 'Reconcile two views of silence in a debate, as respect and as dissent.', 'Concilia dos lecturas del silencio en un debate, como respeto y como disenso.'],
    ['summarize_preserving_nuance', 'resumir_con_matices', 'Condense both readings into one sentence without resolving their ambiguity.', 'Condensa ambas lecturas en una frase sin resolver su ambigüedad.'],
  ],
}

const advice = {
  needs_support: ['teach', 'scaffold'],
  review_due: ['review', 'standard'],
  practicing: ['continue', 'standard'],
  retained: ['continue', 'extend'],
}

// Pure, deterministic, no account cache. Match exact course and capability ids.
// Later evidence cannot stand in for an unobserved prerequisite.
export function adaptiveCurriculum(profile, courseId, level) {
  if (!['en', 'es'].includes(courseId) || typeof level !== 'string') return null
  const band = level.toUpperCase()
  if (!Object.hasOwn(paths, band)) return null
  const es = courseId === 'es'
  const path = paths[band]
  const skills = Array.isArray(profile) ? profile : []
  for (const [index, [enId, esId, enPrompt, esPrompt]] of path.entries()) {
    const capability = es ? 'es:' + band.toLowerCase() + ':' + esId : enId
    const status = skills.find(skill => skill?.capability === capability)?.status
    const known = typeof status === 'string' && Object.hasOwn(advice, status)
    if (status === 'retained' && index < path.length - 1) continue
    const [action, support] = known ? advice[status] : ['diagnose', 'standard']
    return {
      courseId, level: band, capability, action, support, available: false,
      reason: known ? status : 'missing_evidence',
      prompt: es ? esPrompt : enPrompt,
    }
  }
}
