# coding=utf-8
import sys

filepath = r'c:\Users\Usuario\Desktop\AsistenteIA\Restaurantes\AlchiBurger\AlchifyAplicacion\Web\src\app\agenda.tsx'
with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

target = '''        {/* Secondary Info: Phone */}
        <View style={styles.rowPhoneRow}>
        <View style={styles.rowMetaRow}>
          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="account-group-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {reservation.personas} {reservation.personas === 1 ? 'persona' : 'personas'}
            </Text>
          </View>

          <Text style={styles.metaDot}>·</Text>

          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="map-marker-outline" size={14} color={colors.inkSecondary} />
            <Text style={[styles.metaText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {reservation.ubicacion?.nombre || 'Sala'}
            </Text>
          </View>

          <Text style={styles.metaDot}>·</Text>

          <View style={styles.metaItem}>
            <MaterialCommunityIcons name="silverware-fork-knife" size={14} color={colors.primary} />
            <Text style={[styles.metaTableText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
              {tableDisplay}
            </Text>
          </View>
        </View>

        {/* Secondary Info: Phone */}
        <View style={styles.rowPhoneRow}>
          <MaterialCommunityIcons name="phone-outline" size={13} color={colors.muted} />
          <Text style={[styles.rowPhoneText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
            {formatPhone(reservation.telefono)}
          </Text>
        </View>
      </View>'''

replacement = '''        {/* Secondary Info: Phone */}
        <View style={styles.rowPhoneRow}>
          <MaterialCommunityIcons name="phone-outline" size={13} color={colors.muted} />
          <Text style={[styles.rowPhoneText, (isCancelled || isFinished) && styles.rowTextCancelled]}>
            {formatPhone(reservation.telefono)}
          </Text>
        </View>
      </View>'''

if target in content:
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content.replace(target, replacement))
    print("Fixed!")
else:
    print("Target not found")
