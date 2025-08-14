// src/lib/grpc-web-client.ts

import { credentials, GrpcObject, loadPackageDefinition } from '@grpc/grpc-js';
import { loadSync } from '@grpc/proto-loader';
import path from 'path';

const PROTO_DIR = path.resolve(__dirname, '../../../../protos');

const packageOptions = {
  keepCase: true,
  longs: String,
  enums: String,
  defaults: true,
  oneofs: true,
};

const loadProto = (protoPath: string): GrpcObject => {
  const fullPath = path.join(PROTO_DIR, protoPath);
  const packageDefinition = loadSync(fullPath, packageOptions);
  return loadPackageDefinition(packageDefinition);
};

// Load all service protos
const llmProto = loadProto('llm.proto') as any;
const speechProto = loadProto('speech.proto') as any;
const avatarProto = loadProto('avatar.proto') as any;
const memoryProto = loadProto('memory.proto') as any;
const knowledgeProto = loadProto('knowledge.proto') as any;
const searchProto = loadProto('search.proto') as any;
const authProto = loadProto('auth.proto') as any;

// --- Service Clients ---
const createClient = (service: any, address: string) => {
  return new service(address, credentials.createInsecure());
};

export const llmClient = createClient(llmProto.aura.llm.LLMService, 'localhost:50051');
export const speechClient = createClient(speechProto.aura.speech.SpeechService, 'localhost:50052');
export const avatarClient = createClient(avatarProto.aura.avatar.AvatarService, 'localhost:50053');
export const memoryClient = createClient(memoryProto.aura.memory.MemoryService, 'localhost:50054');
export const knowledgeClient = createClient(knowledgeProto.aura.knowledge.KnowledgeService, 'localhost:50055');
export const searchClient = createClient(searchProto.aura.search.SearchService, 'localhost:50056');
export const authClient = createClient(authProto.aura.auth.AuthService, 'localhost:50057');

console.log('gRPC clients initialized');
