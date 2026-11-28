import { useState } from 'react'
import { EditorContent, useEditor, useEditorState } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'

// The rich-text editor (TipTap). It is only loaded on the note page (see App.jsx),
// so the rest of the app stays small.
//
// Props:
//   initialHtml - the note content when the editor opens
//   onChange(html) - called on every edit (the parent debounces and saves)
//   maxChars - the server's size limit; longer content is not passed on to be saved
export default function RichTextEditor({ initialHtml, onChange, maxChars }) {
  const [length, setLength] = useState(initialHtml.length)

  // useEditor creates the editor once. TipTap keeps the content itself,
  // so we only listen to changes with onUpdate.
  const editor = useEditor({
    // StarterKit = bold, italic, underline, strike, headings, lists, quote, code, links, undo/redo.
    extensions: [StarterKit.configure({ link: { openOnClick: false } })],
    content: initialHtml,
    editorProps: { attributes: { class: 'note-content', 'aria-label': 'Note content' } },
    onUpdate: ({ editor }) => {
      const html = editor.getHTML()
      setLength(html.length)
      if (html.length <= maxChars) onChange(html)
    },
  })

  const tooLong = length > maxChars

  return (
    <div className="rounded-2xl border border-slate-200 bg-white">
      {editor && <Toolbar editor={editor} />}
      <div className="note-editor">
        <EditorContent editor={editor} />
      </div>
      <div className={`border-t border-slate-100 px-4 py-2 text-right text-xs ${tooLong ? 'text-red-600' : 'text-slate-400'}`}>
        {tooLong && "This note is too long, so new changes are NOT being saved. Please shorten it. "}
        {length.toLocaleString()} / {maxChars.toLocaleString()} characters
      </div>
    </div>
  )
}

function Toolbar({ editor }) {
  // useEditorState re-renders the toolbar when the selection or formatting changes,
  // so the active buttons light up. (TipTap doesn't re-render React on every keystroke.)
  const s = useEditorState({
    editor,
    selector: ({ editor }) => ({
      bold: editor.isActive('bold'),
      italic: editor.isActive('italic'),
      underline: editor.isActive('underline'),
      h1: editor.isActive('heading', { level: 1 }),
      h2: editor.isActive('heading', { level: 2 }),
      h3: editor.isActive('heading', { level: 3 }),
      bulletList: editor.isActive('bulletList'),
      orderedList: editor.isActive('orderedList'),
      blockquote: editor.isActive('blockquote'),
      code: editor.isActive('code'),
      link: editor.isActive('link'),
      canUndo: editor.can().undo(),
      canRedo: editor.can().redo(),
    }),
  })

  // editor.chain().focus().<command>().run() = "keep the cursor in the editor and do this".
  const run = () => editor.chain().focus()

  function setLink() {
    const previous = editor.getAttributes('link').href || ''
    const url = window.prompt('Link address (leave empty to remove the link)', previous)
    if (url === null) return // cancelled
    if (url.trim() === '') run().extendMarkRange('link').unsetLink().run()
    else run().extendMarkRange('link').setLink({ href: url.trim() }).run()
  }

  return (
    <div className="flex flex-wrap gap-1 border-b border-slate-100 p-2" role="toolbar" aria-label="Formatting">
      <Btn label="Bold" active={s.bold} onClick={() => run().toggleBold().run()}><b>B</b></Btn>
      <Btn label="Italic" active={s.italic} onClick={() => run().toggleItalic().run()}><i>I</i></Btn>
      <Btn label="Underline" active={s.underline} onClick={() => run().toggleUnderline().run()}><u>U</u></Btn>
      <Sep />
      <Btn label="Heading 1" active={s.h1} onClick={() => run().toggleHeading({ level: 1 }).run()}>H1</Btn>
      <Btn label="Heading 2" active={s.h2} onClick={() => run().toggleHeading({ level: 2 }).run()}>H2</Btn>
      <Btn label="Heading 3" active={s.h3} onClick={() => run().toggleHeading({ level: 3 }).run()}>H3</Btn>
      <Sep />
      <Btn label="Bullet list" active={s.bulletList} onClick={() => run().toggleBulletList().run()}>• List</Btn>
      <Btn label="Numbered list" active={s.orderedList} onClick={() => run().toggleOrderedList().run()}>1. List</Btn>
      <Btn label="Quote" active={s.blockquote} onClick={() => run().toggleBlockquote().run()}>❝</Btn>
      <Btn label="Code" active={s.code} onClick={() => run().toggleCode().run()}>{'</>'}</Btn>
      <Btn label="Link" active={s.link} onClick={setLink}>🔗</Btn>
      <Sep />
      <Btn label="Undo" disabled={!s.canUndo} onClick={() => run().undo().run()}>↶</Btn>
      <Btn label="Redo" disabled={!s.canRedo} onClick={() => run().redo().run()}>↷</Btn>
    </div>
  )
}

function Btn({ label, active, disabled, onClick, children }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onClick={onClick}
      className={`min-w-9 rounded-lg px-2 py-1.5 text-sm disabled:opacity-30 ${
        active ? 'bg-indigo-100 text-indigo-700' : 'text-slate-600 hover:bg-slate-100'
      }`}
    >
      {children}
    </button>
  )
}

function Sep() {
  return <span className="mx-1 w-px self-stretch bg-slate-200" aria-hidden="true" />
}
