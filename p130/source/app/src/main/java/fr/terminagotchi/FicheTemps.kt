package fr.terminagotchi

import org.json.JSONObject

/** Arbre de textes de la partie. Les répertoires sont implicites et ne quittent jamais « temps ». */
class FicheTemps private constructor(private val arbre: JSONObject, val path: String) {
    constructor(jeu: Jeu): this(jeu.module("temps").let { m ->
        m.optJSONObject("arbre") ?: JSONObject().also { m.put("arbre",it) }
    }, "temps")
    constructor(parent: FicheTemps, enfant: String): this(parent.arbre, resoudre(parent.path,enfant))

    companion object {
        const val separator = "/"
        private fun resoudre(base: String, enfant: String): String {
            require(!enfant.startsWith('/') && '\\' !in enfant && enfant.none { it.isISOControl() })
            val pile = base.split('/').toMutableList()
            for (nom in enfant.split('/')) when (nom) {
                "", "." -> Unit
                ".." -> { require(pile.size > 1); pile.removeAt(pile.lastIndex) }
                else -> pile.add(nom)
            }
            return pile.joinToString("/")
        }
    }

    override fun equals(other: Any?) = other is FicheTemps && arbre === other.arbre && path == other.path
    override fun hashCode() = path.hashCode()
    val canonicalFile get() = this
    val canonicalPath get() = path
    val parentFile: FicheTemps? get() = if ('/' in path) FicheTemps(arbre,path.substringBeforeLast('/')) else null
    val name get() = path.substringAfterLast('/')
    val isFile get() = arbre.has(path)
    private fun descendants() = arbre.keys().asSequence().filter { it.startsWith("$path/") }
    val isDirectory get() = path == "temps" || descendants().any()
    fun exists() = isFile || isDirectory
    fun list() = descendants().map { it.removePrefix("$path/").substringBefore('/') }.distinct().toList().toTypedArray()
    fun fichiers() = descendants().filter { "/.git/" !in it }.map { FicheTemps(arbre,it) }.toList()
    fun mkdirs() = !isFile
    fun delete() = arbre.remove(path) != null
    fun readText() = arbre.getString(path)
    fun readBytes() = readText().toByteArray(Charsets.UTF_8)
    fun writeText(texte: String) {
        arbre.put(path,texte)
        if (path.startsWith("temps/empreintes/")) setLastModified(0)
    }
    fun appendText(texte: String) = writeText(arbre.optString(path,"") + texte)
    fun setLastModified(date: Long) { arbre.put("date:$path",date) }
    fun date() = arbre.optLong("date:$path")
}
