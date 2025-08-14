# AURA Frontend Interface

A modern, responsive frontend interface for AURA (Advanced Unified Responsive Assistant) built with Next.js 14+, React 18+, and TypeScript.

## Features

- 🚀 **Next.js 14+** with App Router and TypeScript
- 🎨 **Tailwind CSS** with shadcn/ui components
- 📱 **Responsive Design** with mobile-first approach
- 🔄 **Real-time Communication** with Socket.io
- 🎯 **State Management** with Zustand and React Query
- 🎤 **Multi-modal Input** with voice, text, and file support
- 📊 **Data Visualization** with D3.js and Recharts
- ✅ **Type Safety** with strict TypeScript configuration
- 🧪 **Testing Ready** with Vitest and React Testing Library setup

## Technology Stack

### Core Framework
- **Next.js 14+** - React framework with App Router
- **React 18+** - UI library with concurrent features
- **TypeScript** - Type-safe JavaScript with strict mode

### Styling & UI
- **Tailwind CSS** - Utility-first CSS framework
- **shadcn/ui** - High-quality React components
- **Framer Motion** - Animation library
- **Lucide React** - Icon library

### State Management
- **Zustand** - Lightweight state management
- **React Query (TanStack Query)** - Server state management
- **React Hook Form** - Form state management

### Real-time & API
- **Socket.io Client** - WebSocket communication
- **Axios** - HTTP client with interceptors

### Visualization
- **D3.js** - Data visualization for knowledge graphs
- **Recharts** - Chart library for system monitoring

### Development Tools
- **ESLint** - Code linting with Next.js config
- **Prettier** - Code formatting
- **TypeScript** - Static type checking

## Project Structure

```
src/
├── app/                    # Next.js App Router pages
├── components/
│   ├── ui/                # shadcn/ui components
│   ├── chat/              # Chat-specific components
│   ├── layout/            # Layout components
│   └── common/            # Shared components
├── hooks/                 # Custom React hooks
├── stores/                # Zustand stores
├── types/                 # TypeScript type definitions
├── utils/                 # Utility functions
└── lib/                   # Library configurations
```

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm or yarn package manager

### Installation

1. Navigate to the frontend directory:
```bash
cd aura-frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

4. Open [http://localhost:3000](http://localhost:3000) in your browser.

## Available Scripts

- `npm run dev` - Start development server with Turbopack
- `npm run build` - Build for production
- `npm run start` - Start production server
- `npm run lint` - Run ESLint
- `npm run lint:fix` - Fix ESLint issues automatically
- `npm run format` - Format code with Prettier
- `npm run format:check` - Check code formatting
- `npm run type-check` - Run TypeScript type checking
- `npm run clean` - Clean build artifacts

## Configuration

### Environment Variables

Create a `.env.local` file in the root directory:

```env
# AURA Backend Services
NEXT_PUBLIC_API_BASE_URL=http://localhost:8080
NEXT_PUBLIC_WEBSOCKET_URL=ws://localhost:8080
NEXT_PUBLIC_SEARCH_API_URL=http://localhost:8091
NEXT_PUBLIC_HEALTH_API_URL=http://localhost:8097
NEXT_PUBLIC_NEO4J_URL=http://localhost:7474

# Development
NEXT_PUBLIC_DEBUG_MODE=true
```

### TypeScript Configuration

The project uses strict TypeScript configuration with:
- `strict: true`
- `noUncheckedIndexedAccess: true`
- `noImplicitReturns: true`
- `noFallthroughCasesInSwitch: true`
- `exactOptionalPropertyTypes: true`

### ESLint Configuration

ESLint is configured with:
- Next.js recommended rules
- TypeScript support
- Prettier integration
- Custom rules for code quality

## Development Guidelines

### Component Development
- Use functional components with TypeScript
- Implement proper prop types and interfaces
- Follow the component structure in `src/components/`
- Use shadcn/ui components when possible

### State Management
- Use Zustand for client-side state
- Use React Query for server state
- Implement proper error handling
- Follow the store patterns in `src/stores/`

### Styling
- Use Tailwind CSS utility classes
- Follow mobile-first responsive design
- Implement proper semantic HTML
- Ensure accessibility compliance

### API Integration
- Use Axios for HTTP requests
- Implement proper error handling
- Use React Query for caching
- Follow the API patterns in the design document

## Integration with AURA Backend

The frontend is designed to integrate with AURA's microservices:

- **LLM Service** (port 8080) - Chat and AI interactions
- **Search Service** (port 8091) - Web search functionality
- **Memory Service** (port 8001) - Vector memory operations
- **Knowledge Service** (port 8092) - Knowledge graph data
- **Health Monitor** (port 8097) - System health monitoring
- **Neo4j Database** (port 7474) - Graph database queries

## Contributing

1. Follow the established code style and conventions
2. Write TypeScript with proper type definitions
3. Add tests for new components and features
4. Ensure all linting and type checking passes
5. Update documentation as needed

## License

This project is part of the AURA ecosystem and follows the same licensing terms.