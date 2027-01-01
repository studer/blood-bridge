(async () => {
  const response = await fetch(location.href, {
    mode: "same-origin", credentials: "same-origin", redirect: "error",
    headers: typeof bridgeGrant === "string" && bridgeGrant ? {"X-Bridge-Grant": bridgeGrant} : {},
    signal: AbortSignal.timeout(12000)
  })
  if (response.status !== 200 || response.redirected) throw Error("Expected HTTP 200 without redirects")
  const reader = response.body.getReader()
  const limit = typeof bridgeLimit === "number" ? bridgeLimit : 100000
  const decoder = new TextDecoder("utf-8", {fatal: true})
  let size = 0, html = ""
  while (true) {
    const chunk = await reader.read()
    if (chunk.done) break
    size += chunk.value.byteLength
    if (size > limit) throw Error("HTML exceeds the configured byte limit")
    html += decoder.decode(chunk.value, {stream: true})
  }
  return html + decoder.decode()
})()
