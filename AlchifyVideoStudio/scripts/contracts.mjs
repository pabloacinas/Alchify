import {readFile,writeFile} from 'node:fs/promises';
import {compile} from 'json-schema-to-typescript';
const schema=JSON.parse(await readFile(new URL('../contracts/project.schema.json',import.meta.url),'utf8'));
// Pydantic serialization always emits defaults. Require them in the output DTO.
function required(node){if(!node||typeof node!=='object')return;if(node.properties)node.required=Object.keys(node.properties);for(const value of Object.values(node))if(typeof value==='object')required(value);}
required(schema);
await writeFile(new URL('../contracts/project.d.ts',import.meta.url),await compile(schema,'VideoProject',{bannerComment:'/* Generated from Pydantic. Run python -m studio.cli schemas then node scripts/contracts.mjs. */'}));
