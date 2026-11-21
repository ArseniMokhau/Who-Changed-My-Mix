import hardhatEthers from "@nomicfoundation/hardhat-ethers";
import hardhatEthersChaiMatchers from "@nomicfoundation/hardhat-ethers-chai-matchers";
import hardhatMocha from "@nomicfoundation/hardhat-mocha";
import { defineConfig } from "hardhat/config";

// Seconds between blocks on the local node. A real chain is slow (Ethereum ~12 s),
// so the default mimics that. BLOCK_TIME=0 mines every transaction instantly.
const blockTimeSeconds = Number(process.env.BLOCK_TIME ?? 12);

export default defineConfig({
  plugins: [hardhatEthers, hardhatEthersChaiMatchers, hardhatMocha],
  solidity: {
    version: "0.8.28",
    settings: {
      optimizer: { enabled: true, runs: 200 },
    },
  },
  networks: {
    // In-process chain used by `npm test`: instant mining keeps tests fast.
    default: {
      type: "edr-simulated",
      chainType: "l1",
    },
    // Chain served by `npm run node`: mines on an interval like a real chain.
    localchain: {
      type: "edr-simulated",
      chainType: "l1",
      mining:
        blockTimeSeconds > 0
          ? { auto: false, interval: blockTimeSeconds * 1000 }
          : { auto: true, interval: 0 },
    },
    // Client connection to the running node (console or Docker).
    localhost: {
      type: "http",
      chainType: "l1",
      url: process.env.RPC_URL ?? "http://127.0.0.1:8545",
    },
  },
});
