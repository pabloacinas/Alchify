# coding=utf-8
import sys

filepath = r'c:\Users\Usuario\Desktop\AsistenteIA\Restaurantes\AlchiBurger\AlchifyAplicacion\Web\src\app\reserva.tsx'
with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

target = '''              </View>
            ))}
                trackColor={{ false: colors.lineStrong, true: colors.primary }}
                thumbColor={colors.white}
              />
            </View>'''

replacement = '''              </View>
            ))}
          </SectionCard>

          <SectionCard title="Asignación de Mesa">
            <View style={styles.assignmentModes}>
              {/* Option 1: Automática (Recomendada) */}
              <Pressable
                onPress={() => {
                  setTables([]);
                  setInput({ ...input, modo_asignacion: 'automatica', mesa_ids: [] });
                }}
                style={[
                  styles.assignmentCard,
                  input.modo_asignacion === 'automatica' && styles.assignmentCardActive,
                ]}
                accessibilityRole="radio"
                accessibilityState={{ checked: input.modo_asignacion === 'automatica' }}
              >
                <View style={styles.assignmentHead}>
                  <MaterialCommunityIcons
                    name="magic-staff"
                    size={20}
                    color={input.modo_asignacion === 'automatica' ? colors.primary : colors.inkSecondary}
                  />
                  <Text style={styles.assignmentTitle}>Asignación automática</Text>
                  <View style={styles.recommendedBadge}>
                    <Text style={styles.recommendedBadgeText}>Recomendado</Text>
                  </View>
                </View>
                <Text style={styles.assignmentDesc}>
                  Alchify elegirá la combinación óptima de mesas según disponibilidad y comensales.
                </Text>
              </Pressable>

              {/* Option 2: Manual */}
              <Pressable
                onPress={() => setInput({ ...input, modo_asignacion: 'manual' })}
                style={[
                  styles.assignmentCard,
                  input.modo_asignacion === 'manual' && styles.assignmentCardActive,
                ]}
                accessibilityRole="radio"
                accessibilityState={{ checked: input.modo_asignacion === 'manual' }}
              >
                <View style={styles.assignmentHead}>
                  <MaterialCommunityIcons
                    name="hand-pointing-right"
                    size={20}
                    color={input.modo_asignacion === 'manual' ? colors.primary : colors.inkSecondary}
                  />
                  <Text style={styles.assignmentTitle}>Elegir manualmente</Text>
                </View>
                <Text style={styles.assignmentDesc}>
                  Selecciona mesas específicas para la reserva en sala.
                </Text>

                {input.modo_asignacion === 'manual' ? (
                  <View style={styles.manualTableGrid}>
                    {availabilityLoading ? (
                      <Text style={styles.availabilityLoadingText}>Comprobando disponibilidad de mesas…</Text>
                    ) : tables.length === 0 ? (
                      <Text style={styles.availabilityLoadingText}>No hay mesas configuradas en esta zona.</Text>
                    ) : (
                      <>
                        <View style={styles.tablesWrap}>
                          {tables.map((table) => {
                            const isSelected = input.mesa_ids.includes(table.id);
                            const isUnavailable = !table.disponible && !isSelected;

                            return (
                              <Pressable
                                key={table.id}
                                disabled={isUnavailable}
                                onPress={() =>
                                  setInput({
                                    ...input,
                                    mesa_ids: isSelected
                                      ? input.mesa_ids.filter((id) => id !== table.id)
                                      : [...input.mesa_ids, table.id],
                                  })
                                }
                                style={[
                                  styles.tableItem,
                                  isSelected && styles.tableItemSelected,
                                  isUnavailable && styles.tableItemUnavailable,
                                ]}
                                accessibilityRole="checkbox"
                                accessibilityState={{ checked: isSelected, disabled: isUnavailable }}
                              >
                                <Text style={[styles.tableName, isSelected && styles.tableNameSelected]}>
                                  Mesa {table.id}
                                </Text>
                                <Text style={[styles.tableCapacity, isSelected && styles.tableNameSelected]}>
                                  {table.capacidad} plazas
                                </Text>
                                <Text
                                  style={[
                                    styles.tableStatus,
                                    isSelected
                                      ? styles.tableStatusSelected
                                      : isUnavailable
                                      ? styles.tableStatusUnavailable
                                      : styles.tableStatusAvailable,
                                  ]}
                                >
                                  {isSelected ? 'Elegida' : isUnavailable ? 'Ocupada' : 'Libre'}
                                </Text>
                              </Pressable>
                            );
                          })}
                        </View>

                        {/* Capacity balance */}
                        <View style={[styles.capacityBar, capacityDeficit < 0 && styles.capacityBarWarning]}>
                          <Text style={styles.capacityBarText}>
                            {assignedCapacity} plazas para {input.personas} comensales
                          </Text>
                          <Text
                            style={[
                              styles.capacityBarSub,
                              capacityDeficit < 0 ? styles.capacityDeficitText : styles.capacityOkText,
                            ]}
                          >
                            {capacityDeficit >= 0
                              ? f"{capacityDeficit} plazas libres"
                              : f"Faltan {abs(capacityDeficit)} plazas"}
                          </Text>
                        </View>
                      </>
                    )}
                  </View>
                ) : null}
              </Pressable>
            </View>
          </SectionCard>

          {/* Notificación al cliente */}
          <SectionCard>
            <View style={styles.switchRow}>
              <View style={{ flex: 1, paddingRight: spacing.md }}>
                <Text style={styles.switchTitle}>Enviar confirmación al cliente</Text>
                <Text style={styles.switchSubtitle}>
                  El cliente recibirá los datos de su reserva por el canal configurado.
                </Text>
              </View>
              <Switch
                value={input.notificar}
                onValueChange={(notificar) => setInput({ ...input, notificar })}
                trackColor={{ false: colors.lineStrong, true: colors.primary }}
                thumbColor={colors.white}
              />
            </View>'''

replacement = replacement.replace('f"{capacityDeficit} plazas libres"', '${capacityDeficit} plazas libres').replace('f"Faltan {abs(capacityDeficit)} plazas"', 'Faltan  plazas')

if target in content:
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content.replace(target, replacement))
    print("Fixed!")
else:
    print("Target not found")
