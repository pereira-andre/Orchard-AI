'use strict'
// Only the language choice lives outside the vault. No path or content comes from the renderer.
const fs = require('node:fs/promises')
const path = require('node:path')
const {randomUUID} = require('node:crypto')
const choices = new Set(['system','en','pt'])
let system = 'pt', choice = 'system', file

const effective = () => choice === 'system' ? system : choice
const tr = (pt,en) => effective() === 'en' ? en : pt
const snapshot = () => ({choice,system})

async function initialize(folder,locale) {
  file = path.join(folder, 'orchard-language')
  system = /^pt(?:-|_|$)/i.test(locale) ? 'pt' : 'en'
  choice = 'system'
  try {
    const stat = await fs.lstat(file)
    if (!stat.isFile() || stat.nlink!==1 || stat.size>16) return
    const saved = (await fs.readFile(file,'utf8')).trim()
    if (choices.has(saved)) choice = saved
  } catch { /* Missing or unreadable preferences leave the OS language active. */ }
}

async function change(next) {
  if(!choices.has(next)) throw Error(tr('Idioma inválido.','Invalid language.'))
  const temp = file + '.' + randomUUID()
  try {
    await fs.writeFile(temp,next,{flag:'wx',mode:0o600})
    try { await fs.rename(temp,file) }
    catch (error) { await fs.unlink(temp).catch(()=>{}); throw error }
    choice = next
    return effective()
  } catch {
    throw Error(tr('Não consegui guardar o idioma. Verifica as permissões da pasta de dados.',
      'Could not save your language. Check permissions on the data folder.'))
  }
}

module.exports={initialize,change,snapshot,tr,effective}
