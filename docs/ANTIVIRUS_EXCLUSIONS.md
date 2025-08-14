# Antivirus Exclusions for AURA Development

## Overview

When developing AURA, antivirus software can interfere with the development process by:
- Scanning files during compilation, causing slow builds
- Quarantining or blocking legitimate development files
- Interfering with Node.js, Python, and Docker operations
- Causing file system watch issues during development

## Recommended Exclusions

### Project Directory
Add the entire AURA project directory to your antivirus exclusions:
```
F:\AURA - Copy\AURA\
```

### Node.js and npm
Exclude Node.js installation and global npm directories:
```
C:\Program Files\nodejs\
C:\Users\[USERNAME]\AppData\Roaming\npm\
C:\Users\[USERNAME]\AppData\Local\npm-cache\
```

### Python and pip
Exclude Python installation and virtual environments:
```
C:\Python*\
C:\Users\[USERNAME]\AppData\Local\Programs\Python\
.venv_aura\
__pycache__\
```

### Docker
Exclude Docker directories:
```
C:\Program Files\Docker\
C:\ProgramData\Docker\
C:\Users\[USERNAME]\.docker\
```

### Development Tools
Exclude common development tool directories:
```
C:\Users\[USERNAME]\.vscode\
C:\Users\[USERNAME]\.cursor\
node_modules\
.next\
dist\
build\
```

## Platform-Specific Instructions

### Windows Defender
1. Open Windows Security (Windows Defender)
2. Go to "Virus & threat protection"
3. Click "Manage settings" under "Virus & threat protection settings"
4. Scroll down to "Exclusions" and click "Add or remove exclusions"
5. Click "Add an exclusion" and select "Folder"
6. Navigate to and select your AURA project directory

### Norton Antivirus
1. Open Norton
2. Go to "Settings" → "Antivirus"
3. Click "Scans and Risks" tab
4. Under "Exclusions/Low Risks", click "Configure"
5. Add the project directory to exclusions

### McAfee
1. Open McAfee Security Center
2. Go to "Virus and Spyware Protection"
3. Click "Real-Time Scanning"
4. Click "Excluded Files"
5. Add the project directory

### Avast/AVG
1. Open Avast/AVG
2. Go to "Settings" → "General" → "Exceptions"
3. Click "Add Exception"
4. Select "Folder" and add the project directory

### Bitdefender
1. Open Bitdefender
2. Go to "Protection" → "Antivirus"
3. Click "Settings" → "Exclusions"
4. Add the project directory to exclusions

## File Type Exclusions

If you can't exclude entire directories, exclude these file types:
```
*.js
*.ts
*.tsx
*.jsx
*.py
*.json
*.yaml
*.yml
*.md
*.lock
*.log
*.cache
```

## Process Exclusions

Exclude these processes from real-time scanning:
```
node.exe
npm.exe
python.exe
docker.exe
code.exe (VS Code)
cursor.exe (Cursor IDE)
```

## Temporary Disabling

For development sessions, you may temporarily disable real-time protection:

⚠️ **Warning**: Only disable antivirus temporarily and re-enable it after development work.

### Windows Defender
1. Open Windows Security
2. Go to "Virus & threat protection"
3. Click "Manage settings"
4. Turn off "Real-time protection" temporarily

## Verification

After adding exclusions, verify they're working:

1. **Build Test**: Run a full build and check for improved speed
   ```bash
   cd aura-frontend
   npm run build
   ```

2. **Development Server**: Start the dev server and check for smooth operation
   ```bash
   npm run dev
   ```

3. **File Watch**: Verify that file changes are detected quickly during development

## Troubleshooting

### Common Issues

1. **Slow npm install**: Exclude `node_modules` and npm cache directories
2. **Python import errors**: Exclude Python installation and virtual environments
3. **Docker build failures**: Exclude Docker directories and processes
4. **File system watch issues**: Exclude the entire project directory

### Performance Indicators

Signs that antivirus is interfering:
- Slow build times (>30 seconds for small changes)
- File system watch delays (changes not detected immediately)
- Random build failures or permission errors
- High CPU usage during development

### Re-enabling Protection

After development work:
1. Re-enable real-time protection
2. Run a full system scan
3. Keep project directory exclusions in place for future development

## Security Considerations

### Safe Practices
- Only exclude necessary directories
- Keep antivirus enabled for other system areas
- Regularly update antivirus definitions
- Scan downloaded dependencies before use

### Risk Mitigation
- Use reputable package registries (npm, PyPI)
- Verify package integrity with lock files
- Use dependency scanning tools
- Keep development tools updated

## Additional Resources

- [Node.js Antivirus Exclusions](https://nodejs.org/en/docs/guides/antivirus-exclusions/)
- [Docker Desktop Antivirus Exclusions](https://docs.docker.com/desktop/troubleshoot/topics/#antivirus-software)
- [Python Development Best Practices](https://docs.python.org/3/using/windows.html#antivirus-software)

## Support

If you continue experiencing issues after adding exclusions:
1. Check antivirus logs for blocked operations
2. Temporarily disable antivirus to confirm it's the cause
3. Contact your antivirus vendor for development-specific guidance
4. Consider using Windows Subsystem for Linux (WSL) for development