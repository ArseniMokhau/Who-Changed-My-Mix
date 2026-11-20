FROM node:24-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY hardhat.config.ts tsconfig.json ./
COPY contracts ./contracts
COPY scripts ./scripts
RUN npx hardhat build

EXPOSE 8545

# Hardhat binds to 0.0.0.0 automatically inside Docker.
CMD ["npm", "run", "node"]
