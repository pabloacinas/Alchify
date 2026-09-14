import type { Metadata } from "next";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import FinalCta from "@/components/FinalCta";

export const metadata: Metadata = {
  title: "Aviso legal y política de privacidad | Alchify",
  description:
    "Información legal y política de privacidad de Alchify, marca operada por Pablo Acinas Suárez.",
};

const legalNav = [
  ["Aviso legal", "#aviso-legal"],
  ["Privacidad", "#privacidad"],
  ["Datos tratados", "#datos-tratados"],
  ["Derechos", "#derechos"],
  ["Cookies", "#cookies"],
] as const;

export default function LegalPage() {
  return (
    <div className="legal-page">
      <Navbar />
      <main>
        <header className="legal-hero">
          <div className="legal-container">
            <span className="legal-eyebrow">Transparencia y protección de datos</span>
            <h1>Aviso legal y política de privacidad.</h1>
            <p>
              Aquí explicamos quién opera Alchify, qué datos se tratan al utilizar
              esta web y cómo puedes ejercer tus derechos.
            </p>
            <small>Última actualización: 14 de septiembre de 2026</small>
          </div>
        </header>

        <div className="legal-container legal-layout">
          <aside className="legal-index" aria-label="Índice del documento">
            <strong>En esta página</strong>
            <nav>
              {legalNav.map(([label, href]) => (
                <a key={href} href={href}>{label}</a>
              ))}
            </nav>
            <div className="legal-contact-card">
              <span>Contacto de privacidad</span>
              <a href="mailto:alchify.ai@gmail.com">alchify.ai@gmail.com</a>
            </div>
          </aside>

          <article className="legal-document">
            <section id="aviso-legal">
              <span className="legal-section-number">01</span>
              <h2>Aviso legal</h2>

              <h3>Identificación del titular</h3>
              <dl className="legal-facts">
                <div><dt>Titular</dt><dd>Pablo Acinas Suárez</dd></div>
                <div><dt>Marca comercial</dt><dd>Alchify</dd></div>
                <div><dt>Sitio web</dt><dd>www.alchify.co</dd></div>
                <div><dt>Contacto</dt><dd><a href="mailto:alchify.ai@gmail.com">alchify.ai@gmail.com</a></dd></div>
              </dl>

              <h3>Objeto de la web</h3>
              <p>
                Esta web presenta Alchify y permite conocer, probar y solicitar
                información sobre sus servicios de atención y gestión automatizada
                de reservas para restaurantes. La información publicada tiene
                carácter general y no sustituye las condiciones particulares de
                contratación acordadas con cada cliente.
              </p>

              <h3>Uso del sitio</h3>
              <p>
                La persona usuaria se compromete a utilizar la web de forma lícita,
                a no dañar su funcionamiento y a no emplear las demostraciones para
                introducir datos sensibles, datos de terceros sin autorización o
                solicitudes de reservas reales. Los ejemplos y datos mostrados en
                las demos son ficticios y tienen una finalidad exclusivamente
                demostrativa.
              </p>

              <h3>Propiedad intelectual e industrial</h3>
              <p>
                La marca Alchify, el diseño, los textos, el software, los elementos
                gráficos y el resto de contenidos propios están protegidos por la
                normativa aplicable. No se autoriza su reproducción, transformación,
                distribución o explotación fuera de los usos permitidos por la ley
                sin autorización previa del titular.
              </p>

              <h3>Responsabilidad y enlaces externos</h3>
              <p>
                Se procura que la información sea correcta y que el servicio esté
                disponible, pero no puede garantizarse la ausencia absoluta de
                interrupciones o errores. Los enlaces a servicios externos se
                facilitan para permitir funciones concretas —por ejemplo, llamar,
                abrir WhatsApp o acceder a la aplicación— y quedan sujetos a las
                condiciones y políticas del proveedor correspondiente.
              </p>

              <h3>Legislación aplicable</h3>
              <p>
                Este sitio se rige por la legislación española y europea aplicable.
                Cualquier controversia se someterá a los juzgados y tribunales que
                resulten competentes conforme a la normativa vigente, respetando las
                reglas especiales aplicables a consumidores y usuarios.
              </p>
            </section>

            <section id="privacidad">
              <span className="legal-section-number">02</span>
              <h2>Política de privacidad</h2>

              <div className="legal-highlight">
                <strong>Responsable de los datos recogidos en esta web</strong>
                <p>
                  Pablo Acinas Suárez, bajo la marca Alchify. Para cualquier cuestión
                  de protección de datos puedes escribir a{" "}
                  <a href="mailto:alchify.ai@gmail.com">alchify.ai@gmail.com</a>.
                </p>
              </div>

              <h3>Dos contextos de tratamiento diferentes</h3>
              <p>
                Cuando una persona contacta con Alchify a través de esta web, Pablo
                Acinas Suárez actúa como responsable del tratamiento. Cuando Alchify
                presta el servicio de gestión de reservas a un restaurante, el
                restaurante determina las finalidades y actúa, con carácter general,
                como responsable de los datos de sus clientes; Alchify los trata por
                cuenta del restaurante como encargado, conforme a sus instrucciones
                y al acuerdo de encargo aplicable.
              </p>
            </section>

            <section id="datos-tratados">
              <span className="legal-section-number">03</span>
              <h2>Qué datos tratamos y para qué</h2>

              <div className="legal-table-wrap">
                <table>
                  <thead>
                    <tr><th>Contexto</th><th>Datos</th><th>Finalidad y base jurídica</th></tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>Formulario comercial</td>
                      <td>Nombre, restaurante, correo, ciudad, teléfono opcional, sistema actual, interés y mensaje.</td>
                      <td>Responder, preparar una propuesta y organizar una demostración. Base: aplicación de medidas precontractuales solicitadas por la persona interesada.</td>
                    </tr>
                    <tr>
                      <td>Contacto directo</td>
                      <td>Datos identificativos, de contacto y contenido de la comunicación.</td>
                      <td>Atender consultas y mantener la relación profesional. Base: medidas precontractuales, ejecución contractual o interés legítimo en responder.</td>
                    </tr>
                    <tr>
                      <td>Navegación y seguridad</td>
                      <td>Dirección IP, identificadores técnicos, navegador, fecha, hora y registros de solicitud.</td>
                      <td>Entregar la web, prevenir abusos, diagnosticar incidencias y proteger el servicio. Base: interés legítimo en la seguridad y funcionamiento de la web.</td>
                    </tr>
                    <tr>
                      <td>Demo por teléfono o WhatsApp</td>
                      <td>Número de origen, metadatos de la comunicación, voz, mensajes y la transcripción necesaria para mantener la conversación.</td>
                      <td>Proporcionar la prueba solicitada y comprobar el funcionamiento del asistente. Base: solicitud de la persona usuaria e interés legítimo en operar y mejorar la demo.</td>
                    </tr>
                    <tr>
                      <td>Servicio para restaurantes</td>
                      <td>Datos de reserva, contacto del comensal, fecha, hora, número de personas, preferencias, mensajes y datos necesarios para atender la solicitud.</td>
                      <td>Gestionar la reserva por cuenta del restaurante. La base jurídica corresponde al restaurante responsable y Alchify actúa siguiendo sus instrucciones.</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <p className="legal-note">
                No solicitamos categorías especiales de datos a través de la web o
                de la demo. Evita comunicar información médica u otros datos
                sensibles. Las consultas sobre alérgenos deben limitarse a la
                información necesaria para atender la solicitud.
              </p>

              <h3>Decisiones automatizadas e inteligencia artificial</h3>
              <p>
                Alchify utiliza sistemas automatizados para comprender conversaciones
                y ejecutar acciones de reserva según la disponibilidad y las reglas
                configuradas por el restaurante. No utilizamos estos datos para crear
                perfiles publicitarios ni para adoptar decisiones que produzcan efectos
                jurídicos o afecten de forma similar y significativa a una persona. El
                restaurante puede configurar las reglas e intervenir cuando sea necesario.
              </p>

              <h3>Destinatarios y proveedores</h3>
              <p>
                Los datos no se venden. Pueden acceder a ellos proveedores necesarios
                para prestar el servicio: Vercel para alojamiento y entrega de la web;
                FormSubmit para cursar el formulario; Google para la recepción y gestión
                del correo; Twilio para números, llamadas y mensajería; y los proveedores
                técnicos de voz, lenguaje e infraestructura que se configuren para el
                servicio. También podrán comunicarse datos a autoridades cuando exista
                una obligación legal.
              </p>

              <h3>Transferencias internacionales</h3>
              <p>
                Algunos proveedores tecnológicos pueden tratar datos desde países
                situados fuera del Espacio Económico Europeo. Cuando exista una
                transferencia internacional, se utilizará un mecanismo reconocido por
                el RGPD, como una decisión de adecuación o cláusulas contractuales tipo,
                junto con las garantías adicionales que correspondan.
              </p>

              <h3>Plazos de conservación</h3>
              <ul>
                <li><strong>Solicitudes comerciales:</strong> mientras se atiende la consulta y, después, durante el tiempo necesario para realizar el seguimiento solicitado o atender posibles responsabilidades.</li>
                <li><strong>Relaciones contractuales:</strong> durante la prestación del servicio y los plazos legales de conservación y prescripción aplicables.</li>
                <li><strong>Registros técnicos:</strong> durante el periodo estrictamente necesario para seguridad, diagnóstico y prevención de abusos.</li>
                <li><strong>Datos tratados por cuenta de restaurantes:</strong> conforme a las instrucciones del restaurante y a los plazos establecidos en el contrato de encargo.</li>
              </ul>
              <p>
                Al finalizar cada plazo, los datos se eliminarán o anonimizarán; cuando
                exista una obligación de conservación, permanecerán bloqueados y solo
                disponibles para atender responsabilidades legales.
              </p>
            </section>

            <section id="derechos">
              <span className="legal-section-number">04</span>
              <h2>Tus derechos</h2>
              <p>
                Puedes solicitar el acceso a tus datos, su rectificación o supresión,
                la limitación del tratamiento, oponerte cuando proceda y pedir la
                portabilidad. También puedes retirar un consentimiento sin que ello
                afecte a la licitud del tratamiento anterior.
              </p>
              <p>
                Para ejercerlos, escribe a{" "}
                <a href="mailto:alchify.ai@gmail.com">alchify.ai@gmail.com</a> con el
                asunto “Protección de datos”, indicando tu petición y la información
                mínima necesaria para identificarte. Solo se solicitará documentación
                adicional cuando sea imprescindible para verificar la identidad.
              </p>
              <p>
                Si consideras que tus derechos no han sido atendidos correctamente,
                puedes presentar una reclamación ante la{" "}
                <a href="https://www.aepd.es" target="_blank" rel="noreferrer">
                  Agencia Española de Protección de Datos
                </a>.
              </p>

              <h3>Seguridad y confidencialidad</h3>
              <p>
                Aplicamos medidas técnicas y organizativas proporcionales al riesgo para
                proteger los datos frente a accesos no autorizados, alteración, pérdida o
                divulgación. Ningún sistema conectado a internet puede garantizar un
                riesgo cero; por ello, las medidas se revisan y actualizan atendiendo a la
                naturaleza del servicio y a la tecnología disponible.
              </p>

              <h3>Menores de edad</h3>
              <p>
                La web y los servicios comerciales de Alchify se dirigen a profesionales
                y negocios de restauración. No se recaban deliberadamente datos de menores
                a través del formulario comercial.
              </p>
            </section>

            <section id="cookies">
              <span className="legal-section-number">05</span>
              <h2>Cookies y tecnologías similares</h2>
              <p>
                En su configuración actual, la web pública de Alchify no instala cookies
                propias de publicidad ni de analítica. Puede utilizar recursos técnicos
                imprescindibles para entregar la página, protegerla y mantener la sesión
                en servicios que requieren acceso, como la aplicación externa.
              </p>
              <p>
                Al abrir enlaces de terceros —por ejemplo, WhatsApp o la aplicación— esos
                servicios pueden utilizar sus propias cookies conforme a sus políticas.
                Si en el futuro Alchify incorpora cookies no necesarias, se mostrará la
                información correspondiente y se solicitará consentimiento antes de
                instalarlas.
              </p>
            </section>

            <section id="actualizaciones">
              <span className="legal-section-number">06</span>
              <h2>Cambios en esta información</h2>
              <p>
                Esta página puede actualizarse para reflejar cambios legales, técnicos o
                en los proveedores utilizados. La fecha de la versión vigente se muestra
                al principio del documento. Si un cambio afecta de forma sustancial al
                tratamiento, se informará por un medio adecuado.
              </p>
              <div className="legal-sources">
                <strong>Normativa y referencias oficiales</strong>
                <a href="https://eur-lex.europa.eu/eli/reg/2016/679/oj" target="_blank" rel="noreferrer">Reglamento General de Protección de Datos</a>
                <a href="https://www.boe.es/buscar/act.php?id=BOE-A-2002-13758" target="_blank" rel="noreferrer">Ley 34/2002 de servicios de la sociedad de la información</a>
                <a href="https://www.aepd.es" target="_blank" rel="noreferrer">Agencia Española de Protección de Datos</a>
              </div>
              <Link className="button button-dark legal-back" href="/#inicio">
                Volver a Alchify
              </Link>
            </section>
          </article>
        </div>
      </main>
      <FinalCta />
    </div>
  );
}
