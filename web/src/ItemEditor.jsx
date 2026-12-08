import { Icon } from './icons.jsx';

const blank = () => ({ name: '', qty: 1, unit: '', size: '', material: '' });

/* One row per barang. The five cells are a real 2-column grid on phones and a
   single row on wide dialogs, so qty/satuan never get clipped. */
export default function ItemEditor({ items, onChange }) {
  const set = (i, k, v) => onChange(items.map((it, idx) => (idx === i ? { ...it, [k]: v } : it)));
  const drop = i => onChange(items.filter((_, idx) => idx !== i));

  return (
    <div className="items item-list">
      {items.length === 0 && <p className="items-empty">Belum ada barang. Tambah satu baris.</p>}
      {items.map((it, i) => (
        <div className="it item-edit" key={i}>
          <span className="ie-no">{i + 1}</span>
          <input className="ie-name" placeholder="Nama barang" value={it.name || ''}
                 onChange={e => set(i, 'name', e.target.value)} />
          <input className="ie-qty" type="number" min="0" step="any" inputMode="decimal"
                 aria-label="Qty" placeholder="Qty" value={it.qty ?? 1}
                 onChange={e => set(i, 'qty', e.target.value)} />
          <input className="ie-unit" placeholder="Satuan" aria-label="Satuan" value={it.unit || ''}
                 onChange={e => set(i, 'unit', e.target.value)} />
          <input className="ie-size" placeholder="Ukuran" aria-label="Ukuran" value={it.size || ''}
                 onChange={e => set(i, 'size', e.target.value)} />
          <input className="ie-mat" placeholder="Bahan" aria-label="Bahan" value={it.material || ''}
                 onChange={e => set(i, 'material', e.target.value)} />
          <button className="ie-del" type="button" aria-label={`Hapus baris ${i + 1}`}
                  onClick={() => drop(i)}>{Icon.close()}</button>
        </div>
      ))}
      <button className="add-item" type="button" onClick={() => onChange([...items, blank()])}>
        {Icon.plus()}Tambah barang
      </button>
    </div>
  );
}

export { blank as blankItem };
