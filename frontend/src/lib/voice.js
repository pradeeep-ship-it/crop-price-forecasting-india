// Hindi/English voice explanation via the browser SpeechSynthesis API.
// Pure text-building is separated from speech so it can be unit-tested
// in Node; speakSummary degrades gracefully where TTS is unavailable.

const fmtInr = (v) =>
  v === null || v === undefined || Number.isNaN(Number(v))
    ? null
    : Math.round(Number(v)).toLocaleString('en-IN')

/**
 * Build the spoken summary. ctx:
 * {lang, cropName, marketName, horizonDays, currentPrice, forecastPrice,
 *  forecastLower, forecastUpper, changePct, climateScore, climateBand,
 *  recommendationLabel, netGain, isDemo}
 * Missing pieces are omitted, never invented.
 */
export function buildSpeechSummary(ctx) {
  const hi = ctx.lang === 'hi'
  const parts = []
  if (ctx.isDemo) {
    parts.push(hi
      ? 'ध्यान दें, यह नमूना डेटा है, असली मंडी भाव नहीं।'
      : 'Please note, this is sample data, not real mandi prices.')
  }
  const current = fmtInr(ctx.currentPrice)
  const forecast = fmtInr(ctx.forecastPrice)
  if (current && ctx.cropName && ctx.marketName) {
    parts.push(hi
      ? `${ctx.marketName} में ${ctx.cropName} का नवीनतम मॉडल भाव ${current} रुपये प्रति क्विंटल है।`
      : `The latest modal price of ${ctx.cropName} in ${ctx.marketName} is ${current} rupees per quintal.`)
  }
  if (forecast && ctx.horizonDays) {
    let sentence = hi
      ? `${ctx.horizonDays} दिनों में पूर्वानुमान भाव लगभग ${forecast} रुपये प्रति क्विंटल है`
      : `In ${ctx.horizonDays} days, the forecast price is about ${forecast} rupees per quintal`
    const lower = fmtInr(ctx.forecastLower)
    const upper = fmtInr(ctx.forecastUpper)
    if (lower && upper) {
      sentence += hi
        ? `, और सीमा ${lower} से ${upper} रुपये तक है`
        : `, with a range of ${lower} to ${upper} rupees`
    }
    if (ctx.changePct !== null && ctx.changePct !== undefined) {
      const change = Math.abs(Number(ctx.changePct)).toFixed(1)
      const up = Number(ctx.changePct) >= 0
      sentence += hi
        ? `। यह लगभग ${change} प्रतिशत ${up ? 'बढ़ोतरी' : 'गिरावट'} है।`
        : `. That is about a ${change} percent ${up ? 'rise' : 'fall'}.`
    } else {
      sentence += hi ? '।' : '.'
    }
    parts.push(sentence)
  }
  if (ctx.climateScore !== null && ctx.climateScore !== undefined) {
    const bandHi = { low: 'कम', moderate: 'मध्यम', high: 'अधिक', severe: 'गंभीर' }
    parts.push(hi
      ? `जलवायु तनाव सूचकांक 100 में से ${Math.round(ctx.climateScore)} है, यानी ${bandHi[ctx.climateBand] || ''}। यह केवल हाल के मौसम का वर्णन है, भाव का कारण सिद्ध नहीं करता।`
      : `The climate stress index is ${Math.round(ctx.climateScore)} out of 100, which is ${ctx.climateBand || ''}. This only describes recent weather; it does not prove weather caused any price change.`)
  }
  if (ctx.recommendationLabel) {
    let sentence = hi
      ? `आपकी लागत के अनुसार मार्गदर्शन है: ${ctx.recommendationLabel}।`
      : `Based on your costs, the guidance is: ${ctx.recommendationLabel}.`
    const gain = fmtInr(ctx.netGain)
    if (gain !== null && ctx.netGain !== null && ctx.netGain !== undefined) {
      sentence += hi
        ? ` रोकने से अपेक्षित लाभ लगभग ${gain} रुपये है।`
        : ` The expected gain from holding is about ${gain} rupees.`
    }
    parts.push(sentence)
  }
  parts.push(hi
    ? 'यह केवल निर्णय-सहायता है, भाव की गारंटी नहीं। बेचने से पहले लाइव भाव पुष्टि करें।'
    : 'This is decision support only, not a price guarantee. Confirm the live rate before selling.')
  return parts.join(' ')
}

export function speechSupported(synth, Utterance) {
  const s = synth ?? (typeof window !== 'undefined' ? window.speechSynthesis : undefined)
  const hasUtterance = Utterance !== undefined
    || typeof SpeechSynthesisUtterance !== 'undefined'
  return Boolean(s && typeof s.speak === 'function' && hasUtterance)
}

/**
 * Speak text in hi-IN/en-IN, preferring a matching voice when the browser
 * exposes one. Returns {ok:true, utterance} or {ok:false, reason}.
 * synth/Utterance are injectable for tests.
 */
export function speakSummary(text, lang, { synth, Utterance, onEnd, onError } = {}) {
  const s = synth ?? (typeof window !== 'undefined' ? window.speechSynthesis : undefined)
  const U = Utterance ?? (typeof SpeechSynthesisUtterance !== 'undefined'
    ? SpeechSynthesisUtterance : undefined)
  if (!s || typeof s.speak !== 'function' || !U) {
    return { ok: false, reason: 'unsupported' }
  }
  if (!text) return { ok: false, reason: 'empty' }
  try {
    if (typeof s.cancel === 'function') s.cancel()
    const utterance = new U(text)
    utterance.lang = lang === 'hi' ? 'hi-IN' : 'en-IN'
    utterance.rate = 0.95
    if (typeof s.getVoices === 'function') {
      const voices = s.getVoices() || []
      const wanted = utterance.lang.toLowerCase()
      const voice = voices.find((v) => v.lang?.toLowerCase() === wanted)
        || voices.find((v) => v.lang?.toLowerCase().startsWith(wanted.slice(0, 2)))
      if (voice) utterance.voice = voice
    }
    if (onEnd) utterance.onend = onEnd
    if (onError) utterance.onerror = onError
    s.speak(utterance)
    return { ok: true, utterance }
  } catch {
    return { ok: false, reason: 'error' }
  }
}

export function stopSpeaking(synth) {
  const s = synth ?? (typeof window !== 'undefined' ? window.speechSynthesis : undefined)
  if (s && typeof s.cancel === 'function') s.cancel()
}
