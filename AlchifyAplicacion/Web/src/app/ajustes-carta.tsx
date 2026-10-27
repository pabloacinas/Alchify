import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { Switch, Text, View } from 'react-native';
import { AppShell } from '@/components/app-shell';
import { Field, PrimaryButton, ScreenState, SectionCard } from '@/components/ui';
import { api } from '@/lib/api';
import type { ProductoPedido } from '@/types/api';

export default function CartaPedidosScreen() {
  const [items, setItems] = useState<ProductoPedido[]>([]);
  const [editing, setEditing] = useState<ProductoPedido | null>(null);
  const [nombre, setNombre] = useState('');
  const [precio, setPrecio] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [aliases, setAliases] = useState('');
  const [activo, setActivo] = useState(true);
  const [disponiblePedidos, setDisponiblePedidos] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const load = useCallback(async () => {
    try { setItems((await api.cartaPedidos()).items); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo cargar la carta.'); }
    finally { setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { void load(); }, [load]));

  function select(item: ProductoPedido | null) {
    setEditing(item); setNombre(item?.nombre || ''); setDescripcion(item?.descripcion || '');
    setPrecio(item ? (item.precio_centimos / 100).toFixed(2) : '');
    setAliases(item?.aliases.join(', ') || ''); setActivo(item?.activo ?? true);
    setDisponiblePedidos(item?.disponible_para_pedidos ?? false); setError('');
  }
  async function save() {
    if (saving.current) return;
    const value = precio.trim().replace(',', '.');
    if (!nombre.trim() || !/^\d+(\.\d{1,2})?$/.test(value)) { setError('Indica nombre y precio válido en euros.'); return; }
    saving.current = true; setBusy(true); setError('');
    try {
      const [euros, decimals = ''] = value.split('.');
      await api.guardarProductoPedido({ nombre, descripcion, aliases: aliases.split(',').map(x => x.trim()).filter(Boolean), precio_centimos: Number(euros) * 100 + Number(decimals.padEnd(2, '0')), activo, disponible_para_pedidos: disponiblePedidos, version: editing?.version ?? 1 }, editing?.id);
      select(null); await load();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'No se pudo guardar.'); }
    finally { saving.current = false; setBusy(false); }
  }
  return <AppShell title="Carta" subtitle="Productos, precios y disponibilidad para pedidos.">
    {error ? <Text accessibilityRole="alert">{error}</Text> : null}
    <SectionCard>
      <Text>{editing ? `Editar ${editing.nombre}` : 'Añadir producto'}</Text>
      <Field label="Nombre" value={nombre} onChangeText={setNombre} maxLength={200} />
      <Field label="Precio final (€)" value={precio} onChangeText={setPrecio} keyboardType="decimal-pad" />
      <Field label="Descripción" value={descripcion} onChangeText={setDescripcion} maxLength={500} />
      <Field label="Otros nombres, separados por comas" value={aliases} onChangeText={setAliases} />
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Text>Producto activo</Text><Switch accessibilityLabel="Producto activo" value={activo} onValueChange={setActivo} disabled={busy} /></View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Text>Disponible para pedidos</Text><Switch accessibilityLabel="Disponible para pedidos" value={disponiblePedidos} onValueChange={setDisponiblePedidos} disabled={busy} /></View>
      <PrimaryButton label="Guardar producto" onPress={save} disabled={busy} />
      {editing ? <PrimaryButton label="Cancelar edición" tone="quiet" onPress={() => select(null)} disabled={busy} /> : null}
    </SectionCard>
    {loading ? <ScreenState loading title="Cargando carta" message="Consultando productos." /> : items.map(item => <SectionCard key={item.id}>
      <Text style={{ fontWeight: '700' }}>{item.nombre} · {(item.precio_centimos / 100).toFixed(2)} €</Text>
      <Text>{!item.activo ? 'Desactivado' : item.disponible_para_pedidos ? 'Disponible para pedidos' : 'Solo carta'}{item.descripcion ? ` · ${item.descripcion}` : ''}</Text>
      <PrimaryButton label={`Editar ${item.nombre}`} tone="quiet" onPress={() => select(item)} disabled={busy} />
    </SectionCard>)}
  </AppShell>;
}
