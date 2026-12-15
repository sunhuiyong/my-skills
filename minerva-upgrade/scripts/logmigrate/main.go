// logmigrate 是一个类型感知的日志迁移工具。
//
// 利用 go/packages + go/types 进行类型推断，自动化 minerva/log 遗留 API
// 到 log.L(ctx).Error(..., zap.Field) 模式的全量迁移。
//
// 用法（复制到项目 cmd/logmigrate/ 后使用）：
//
//	go run ./cmd/logmigrate -mode=all                          # ★ 一键全量迁移（推荐）
//	go run ./cmd/logmigrate -mode=check                        # ★ 迁移后验证
//	go run ./cmd/logmigrate -mode=all -dir=app                 # 仅扫描 app/
//	go run ./cmd/logmigrate -mode=all -exclude=vendor,testdata # 排除多个目录
//	go run ./cmd/logmigrate -mode=migrate                      # 遗留调用迁移（全部 Phase）
//	go run ./cmd/logmigrate -mode=migrate -phase=1             # 仅 Phase 1
//	go run ./cmd/logmigrate -mode=migrate -phase=2             # 仅 Phase 2
//	go run ./cmd/logmigrate -mode=migrate -phase=3             # 仅 Phase 3
//	go run ./cmd/logmigrate -mode=replace-zap-any              # zap.Any → 类型特定
//	go run ./cmd/logmigrate -mode=fix-err-deref                # err.Error() → zap.Error
//	go run ./cmd/logmigrate -mode=fix-invoker                  # invoker 包 → minerva 模块
//	go run ./cmd/logmigrate -mode=retire-trace                 # 移除 vega/trace 代码
//	go run ./cmd/logmigrate -mode=scan                         # 扫描 zap.Any 统计
//	go run ./cmd/logmigrate -mode=scan-err-deref               # 扫描空指针风险
//	go run ./cmd/logmigrate -mode=report-no-ctx                # 上下文分析报告
//
// 要求：golang.org/x/tools 依赖（临时添加，迁移完删除）
//
//	go get golang.org/x/tools/go/packages
package main

import (
	"bytes"
	"flag"
	"fmt"
	"go/ast"
	"go/format"
	"go/token"
	"go/types"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"golang.org/x/tools/go/packages"
)

var (
	mode    = flag.String("mode", "scan", "运行模式：scan | replace-zap-any | fix-err-deref | scan-err-deref | migrate | fix-invoker | retire-trace | report-no-ctx | all | check")
	dir     = flag.String("dir", ".", "扫描目录（相对于项目根目录）")
	exclude = flag.String("exclude", "vendor", "排除目录（逗号分隔）")
	phase   = flag.Int("phase", 0, "migrate 阶段：1/2/3（0=全部）")
	logPkg  = flag.String("log-pkg", "git.dz11.com/vega/minerva/log", "日志包 import 路径")
)

func main() {
	flag.Parse()

	switch *mode {
	case "scan":
		runScan()
	case "replace-zap-any":
		runReplaceZapAny()
	case "fix-err-deref":
		runFixErrDeref()
	case "scan-err-deref":
		runScanErrDeref()
	case "migrate":
		runMigrate()
	case "fix-invoker":
		runFixInvoker()
	case "retire-trace":
		runRetireTrace()
	case "report-no-ctx":
		runReportNoCtx()
	case "all":
		runAll()
	case "check":
		runCheck()
	default:
		fmt.Fprintf(os.Stderr, "未知模式: %s\n可用: scan | replace-zap-any | fix-err-deref | scan-err-deref | migrate | fix-invoker | retire-trace | report-no-ctx | all | check\n", *mode)
		os.Exit(1)
	}
}

// ════════════════════════════════════════════════════════════════
// 包加载
// ════════════════════════════════════════════════════════════════

func loadPackages(dir string) ([]*packages.Package, error) {
	patterns := collectPackagePatterns(dir)
	if len(patterns) == 0 {
		return nil, fmt.Errorf("目录 %s 下未找到 Go 包", dir)
	}
	cfg := &packages.Config{
		Mode: packages.NeedName | packages.NeedFiles | packages.NeedSyntax |
			packages.NeedTypes | packages.NeedTypesInfo | packages.NeedImports | packages.NeedDeps,
		Dir:   ".",
		Tests: false,
	}
	// 自动检测 vendor 目录，确保 go list 使用 vendor 模式
	if _, err := os.Stat("vendor"); err == nil {
		cfg.Env = append(os.Environ(), "GOFLAGS=-mod=vendor")
	}
	pkgs, err := packages.Load(cfg, patterns...)
	if err != nil {
		return nil, fmt.Errorf("加载包失败: %w", err)
	}
	for _, pkg := range pkgs {
		for _, e := range pkg.Errors {
			fmt.Fprintf(os.Stderr, "警告: 包 %s 加载错误: %s\n", pkg.PkgPath, e)
		}
	}
	return pkgs, nil
}

// collectPackagePatterns 收集目录下所有含 .go 文件的包路径模式
func collectPackagePatterns(dir string) []string {
	excludeSet := make(map[string]bool)
	if *exclude != "" {
		for _, e := range strings.Split(*exclude, ",") {
			if e = strings.TrimSpace(e); e != "" {
				excludeSet[e] = true
			}
		}
	}
	dirSet := make(map[string]bool)
	filepath.Walk(dir, func(path string, info os.FileInfo, err error) error {
		if err != nil {
			return nil
		}
		if info.IsDir() {
			if excludeSet[info.Name()] || (strings.HasPrefix(info.Name(), ".") && info.Name() != ".") {
				return filepath.SkipDir
			}
			return nil
		}
		if strings.HasSuffix(path, ".go") && !strings.HasSuffix(path, "_test.go") {
			dirSet[filepath.Dir(path)] = true
		}
		return nil
	})
	patterns := make([]string, 0, len(dirSet))
	for d := range dirSet {
		patterns = append(patterns, "./"+d)
	}
	sort.Strings(patterns)
	return patterns
}

// ════════════════════════════════════════════════════════════════
// 文件写回 + import 管理
// ════════════════════════════════════════════════════════════════

// importLocalName 返回 import spec 在代码中使用的标识符名。
// 有别名时返回别名，否则从 import path 提取最后一段作为默认包名。
func importLocalName(spec *ast.ImportSpec, quotedPath string) string {
	if spec.Name != nil && spec.Name.Name != "" && spec.Name.Name != "_" && spec.Name.Name != "." {
		return spec.Name.Name
	}
	p := strings.Trim(quotedPath, `"`)
	parts := strings.Split(p, "/")
	return parts[len(parts)-1]
}

// removeDuplicateImports 清理同一路径的重复 import
// 如果同一路径有带别名和不带别名两个 import，保留不带别名的那个（默认包名）
// 这样迁移工具生成的代码引用默认包名时不会出错
func removeDuplicateImports(file *ast.File) {
	// 收集所有 import 块中所有 spec，跨块去重
	type importEntry struct {
		spec  *ast.ImportSpec
		gdIdx int // 所属 GenDecl 在 file.Decls 中的索引
		spIdx int // 在该 GenDecl.Specs 中的索引
	}
	pathMap := make(map[string][]importEntry)
	for di, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for si, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if !ok {
				continue
			}
			path := imp.Path.Value
			pathMap[path] = append(pathMap[path], importEntry{imp, di, si})
		}
	}
	// 找到需要移除的 entry
	type removeKey struct {
		gdIdx, spIdx int
	}
	removeSet := make(map[removeKey]bool)
	for _, entries := range pathMap {
		if len(entries) <= 1 {
			continue
		}
		// 同一路径有多个 import，优先保留有别名的（代码中实际使用别名标识符），否则保留第一个
		keepIdx := 0
		for i, e := range entries {
			if e.spec.Name != nil && e.spec.Name.Name != "" && e.spec.Name.Name != "_" {
				keepIdx = i
				break
			}
		}
		for i, e := range entries {
			if i != keepIdx {
				removeSet[removeKey{e.gdIdx, e.spIdx}] = true
			}
		}
	}
	if len(removeSet) == 0 {
		return
	}

	// 对于每组重复 import，收集被移除 import 的标识符名和保留 import 的标识符名，
	// 然后遍历 AST 将所有引用从被移除标识符重写为保留标识符
	for path, entries := range pathMap {
		if len(entries) <= 1 {
			continue
		}
		// 找出保留的那个 entry 的 index（同上面 keepIdx 逻辑）
		keepIdx := 0
		for i, e := range entries {
			if e.spec.Name != nil && e.spec.Name.Name != "" && e.spec.Name.Name != "_" {
				keepIdx = i
				break
			}
		}
		// 获取保留 import 使用的标识符名
		keptName := importLocalName(entries[keepIdx].spec, path)

		// 收集所有被移除 import 的标识符名
		removedNames := make(map[string]bool)
		for i, e := range entries {
			if i != keepIdx {
				rn := importLocalName(e.spec, path)
				if rn != keptName {
					removedNames[rn] = true
				}
			}
		}
		// 遍历 AST，重写所有 SelectorExpr 中 X 为被移除标识符的引用
		if len(removedNames) > 0 {
			ast.Inspect(file, func(n ast.Node) bool {
				sel, ok := n.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				ident, ok := sel.X.(*ast.Ident)
				if !ok {
					return true
				}
				if removedNames[ident.Name] {
					ident.Name = keptName
				}
				return true
			})
		}
	}

	// 重建每个 import 块的 Specs
	for di, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		var newSpecs []ast.Spec
		for si, spec := range gd.Specs {
			if !removeSet[removeKey{di, si}] {
				newSpecs = append(newSpecs, spec)
			}
		}
		gd.Specs = newSpecs
	}
	// 同步 file.Imports
	var newImports []*ast.ImportSpec
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for _, spec := range gd.Specs {
			if imp, ok := spec.(*ast.ImportSpec); ok {
				newImports = append(newImports, imp)
			}
		}
	}
	file.Imports = newImports
}

func writeBackFile(fset *token.FileSet, file *ast.File, filePath string) bool {
	// 写回前清理重复 import
	removeDuplicateImports(file)
	var buf bytes.Buffer
	if err := format.Node(&buf, fset, file); err != nil {
		fmt.Fprintf(os.Stderr, "格式化 %s 失败: %v\n", filePath, err)
		return false
	}
	if err := os.WriteFile(filePath, buf.Bytes(), 0644); err != nil {
		fmt.Fprintf(os.Stderr, "写入 %s 失败: %v\n", filePath, err)
		return false
	}
	fmt.Printf("✓ %s\n", filePath)
	return true
}

func ensureImport(file *ast.File, importPath string) {
	quoted := `"` + importPath + `"`
	// 检查 file.Imports（初始解析填充）
	for _, imp := range file.Imports {
		if imp.Path.Value == quoted {
			return
		}
	}
	// 再检查实际 GenDecl Specs（可能被前一次 ensureImport 修改但 file.Imports 未同步）
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for _, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if ok && imp.Path.Value == quoted {
				return
			}
		}
	}
	spec := &ast.ImportSpec{Path: &ast.BasicLit{Kind: token.STRING, Value: quoted}}
	// 找到第一个 import 声明块并追加
	for _, decl := range file.Decls {
		if gd, ok := decl.(*ast.GenDecl); ok && gd.Tok == token.IMPORT {
			gd.Specs = append(gd.Specs, spec)
			file.Imports = append(file.Imports, spec) // 同步 file.Imports
			return
		}
	}
	gd := &ast.GenDecl{Tok: token.IMPORT, Lparen: 1, Specs: []ast.Spec{spec}}
	file.Decls = append([]ast.Decl{gd}, file.Decls...)
	file.Imports = append(file.Imports, spec) // 同步 file.Imports
}

func ensureZapImport(file *ast.File) { ensureImport(file, "go.uber.org/zap") }

// ensureContextImport 确保 context 包被导入
// 兼容旧版 golang.org/x/net/context 路径
func ensureContextImport(file *ast.File) {
	// 如果已有 "context" 或 "golang.org/x/net/context"，则无需添加
	for _, imp := range file.Imports {
		path := strings.Trim(imp.Path.Value, `"`)
		if path == "context" || path == "golang.org/x/net/context" {
			return
		}
	}
	// 再检查 GenDecl Specs
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for _, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if !ok {
				continue
			}
			path := strings.Trim(imp.Path.Value, `"`)
			if path == "context" || path == "golang.org/x/net/context" {
				return
			}
		}
	}
	ensureImport(file, "context")
}

// ════════════════════════════════════════════════════════════════
// 类型工具
// ════════════════════════════════════════════════════════════════

// isZapOrLogPkg 检查标识符是否引用 zap 或 minerva/log 包
func isZapOrLogPkg(ident *ast.Ident, info *types.Info) bool {
	if info == nil {
		return false
	}
	obj := info.ObjectOf(ident)
	if obj == nil {
		return ident.Name == "zap" || ident.Name == "log"
	}
	pkgName, ok := obj.(*types.PkgName)
	if !ok {
		return false
	}
	path := pkgName.Imported().Path()
	return path == "go.uber.org/zap" || strings.HasSuffix(path, "/log")
}

func isMinervaLogPkgExact(ident *ast.Ident, info *types.Info) bool {
	obj := info.ObjectOf(ident)
	if obj == nil {
		return false
	}
	pkgName, ok := obj.(*types.PkgName)
	if !ok {
		return false
	}
	return pkgName.Imported().Path() == *logPkg
}

func isZapFieldType(expr ast.Expr, info *types.Info) bool {
	t := info.TypeOf(expr)
	if t == nil {
		return false
	}
	s := t.String()
	return s == "go.uber.org/zap/zapcore.Field" || s == "go.uber.org/zap.Field"
}

func isErrorType(t types.Type) bool {
	iface := types.Universe.Lookup("error").Type().Underlying().(*types.Interface)
	return types.Implements(t, iface) || types.Implements(types.NewPointer(t), iface)
}

func isStringerType(t types.Type) bool {
	mset := types.NewMethodSet(t)
	for i := 0; i < mset.Len(); i++ {
		sel := mset.At(i)
		if sel.Obj().Name() == "String" {
			sig, ok := sel.Obj().Type().(*types.Signature)
			if ok && sig.Params().Len() == 0 && sig.Results().Len() == 1 {
				if basic, ok := sig.Results().At(0).Type().(*types.Basic); ok && basic.Kind() == types.String {
					return true
				}
			}
		}
	}
	return false
}

// implementsContextInterface 检查类型是否实现了 context.Context 接口
func implementsContextInterface(t types.Type) bool {
	methods := types.NewMethodSet(t)
	required := map[string]bool{"Deadline": false, "Done": false, "Err": false, "Value": false}
	for i := 0; i < methods.Len(); i++ {
		if _, ok := required[methods.At(i).Obj().Name()]; ok {
			required[methods.At(i).Obj().Name()] = true
		}
	}
	for _, found := range required {
		if !found {
			return false
		}
	}
	return true
}

// ════════════════════════════════════════════════════════════════
// zap.Any 类型映射
// ════════════════════════════════════════════════════════════════

func typeToZapFunc(t types.Type, key string) string {
	if isErrorType(t) {
		if key == `"error"` || key == `"err"` {
			return "Error"
		}
		return "NamedError"
	}
	if f, ok := checkNamedType(t); ok {
		return f
	}
	switch u := t.Underlying().(type) {
	case *types.Basic:
		return basicTypeToZapFunc(u)
	case *types.Slice:
		return sliceTypeToZapFunc(u)
	case *types.Pointer:
		return pointerTypeToZapFunc(u)
	case *types.Interface:
		if isStringerType(t) {
			return "Stringer"
		}
		return "Any"
	default:
		return "Any"
	}
}

func checkNamedType(t types.Type) (string, bool) {
	named, ok := t.(*types.Named)
	if !ok || named.Obj().Pkg() == nil || named.Obj().Pkg().Path() != "time" {
		return "", false
	}
	switch named.Obj().Name() {
	case "Time":
		return "Time", true
	case "Duration":
		return "Duration", true
	}
	return "", false
}

func basicTypeToZapFunc(b *types.Basic) string {
	switch b.Kind() {
	case types.String:
		return "String"
	case types.Bool:
		return "Bool"
	case types.Int:
		return "Int"
	case types.Int8:
		return "Int8"
	case types.Int16:
		return "Int16"
	case types.Int32:
		return "Int32"
	case types.Int64:
		return "Int64"
	case types.Uint:
		return "Uint"
	case types.Uint8:
		return "Uint8"
	case types.Uint16:
		return "Uint16"
	case types.Uint32:
		return "Uint32"
	case types.Uint64:
		return "Uint64"
	case types.Float32:
		return "Float32"
	case types.Float64:
		return "Float64"
	case types.Uintptr:
		return "Uint64"
	default:
		return "Any"
	}
}

func sliceTypeToZapFunc(s *types.Slice) string {
	basic, ok := s.Elem().Underlying().(*types.Basic)
	if !ok {
		return "Any"
	}
	switch basic.Kind() {
	case types.Byte:
		return "Binary"
	case types.String:
		return "Strings"
	case types.Bool:
		return "Bools"
	case types.Int:
		return "Ints"
	case types.Int8:
		return "Int8s"
	case types.Int16:
		return "Int16s"
	case types.Int32:
		return "Int32s"
	case types.Int64:
		return "Int64s"
	case types.Uint:
		return "Uints"
	case types.Uint16:
		return "Uint16s"
	case types.Uint32:
		return "Uint32s"
	case types.Uint64:
		return "Uint64s"
	case types.Float32:
		return "Float32s"
	case types.Float64:
		return "Float64s"
	default:
		return "Any"
	}
}

func pointerTypeToZapFunc(p *types.Pointer) string {
	elem := p.Elem()
	if named, ok := elem.(*types.Named); ok && named.Obj().Pkg() != nil && named.Obj().Pkg().Path() == "time" {
		switch named.Obj().Name() {
		case "Time":
			return "Timep"
		case "Duration":
			return "Durationp"
		}
	}
	basic, ok := elem.Underlying().(*types.Basic)
	if !ok {
		return "Any"
	}
	switch basic.Kind() {
	case types.String:
		return "Stringp"
	case types.Bool:
		return "Boolp"
	case types.Int:
		return "Intp"
	case types.Int8:
		return "Int8p"
	case types.Int16:
		return "Int16p"
	case types.Int32:
		return "Int32p"
	case types.Int64:
		return "Int64p"
	case types.Uint:
		return "Uintp"
	case types.Uint8:
		return "Uint8p"
	case types.Uint16:
		return "Uint16p"
	case types.Uint32:
		return "Uint32p"
	case types.Uint64:
		return "Uint64p"
	case types.Float32:
		return "Float32p"
	case types.Float64:
		return "Float64p"
	default:
		return "Any"
	}
}

// minervaLogFieldFuncs 是 minerva/log 包暴露的字段构造函数白名单
var minervaLogFieldFuncs = map[string]bool{
	"Skip": true, "Binary": true, "Bool": true, "ByteString": true,
	"Complex128": true, "Complex64": true, "Float64": true, "Float32": true,
	"Int": true, "Int32": true, "Int64": true, "Int16": true, "Int8": true,
	"String": true, "Uint": true, "Uint64": true, "Uint32": true,
	"Uint16": true, "Uint8": true, "Uintptr": true, "Reflect": true,
	"Namespace": true, "Stringer": true, "Time": true, "Stack": true,
	"Duration": true, "Object": true, "Any": true,
}

// needZapQualifier 判断是否需要 zap 包限定符
// 始终返回 true（除非当前包就是 zap），所有字段构造函数统一使用 zap.X() 而非 log.X()
func needZapQualifier(currentPkg string, zapFunc string) bool {
	if currentPkg == "zap" {
		return false
	}
	return true
}

// ════════════════════════════════════════════════════════════════
// AST 构建辅助
// ════════════════════════════════════════════════════════════════

// relocateCommentsBeforeCall 将 CallExpr.Fun（SelectorExpr）内部的注释
// 重定位到 CallExpr 之前，避免 go/format 将注释错误插入到 "log." 和 "Error(...)" 之间。
//
// 根因：新创建的 AST 节点 Pos 为零值，而注释保留了原始位置，
// go/printer 根据位置排序输出注释，导致注释被夹在 SelectorExpr 内部。
// 修复：将注释的 Slash 位置设为 CallExpr.Pos()-1，让 printer 在调用之前输出。
func relocateCommentsBeforeCall(file *ast.File, ce *ast.CallExpr) {
	sel, ok := ce.Fun.(*ast.SelectorExpr)
	if !ok {
		return
	}
	selStart := sel.Pos()
	selEnd := sel.End()
	if selStart == 0 || selEnd == 0 {
		return
	}
	targetPos := ce.Pos()
	if targetPos <= 1 {
		return
	}
	for _, cg := range file.Comments {
		if cg.Pos() >= selStart && cg.End() <= selEnd {
			for _, c := range cg.List {
				c.Slash = targetPos - 1
			}
		}
	}
}

func buildLCtxCall(logPkgName string, ctxExpr ast.Expr) *ast.CallExpr {
	return &ast.CallExpr{
		Fun:  &ast.SelectorExpr{X: &ast.Ident{Name: logPkgName}, Sel: &ast.Ident{Name: "L"}},
		Args: []ast.Expr{ctxExpr},
	}
}

// buildLogCallExpr 构建日志方法调用的 Fun 部分。
// 有 ctx 时：log.L(ctx).Error => SelectorExpr{X: CallExpr{log.L(ctx)}, Sel: Error}
// 无 ctx 时：log.Error         => SelectorExpr{X: Ident{log}, Sel: Error}
func buildLogCallExpr(logAlias string, ctxExpr ast.Expr, method string) *ast.SelectorExpr {
	if ctxExpr != nil {
		return &ast.SelectorExpr{X: buildLCtxCall(logAlias, ctxExpr), Sel: &ast.Ident{Name: method}}
	}
	return &ast.SelectorExpr{X: &ast.Ident{Name: logAlias}, Sel: &ast.Ident{Name: method}}
}

func buildMethodCall(receiver ast.Expr, method string, args []ast.Expr) *ast.CallExpr {
	return &ast.CallExpr{
		Fun:  &ast.SelectorExpr{X: receiver, Sel: &ast.Ident{Name: method}},
		Args: args,
	}
}

func buildZapCall(pkg, funcName string, args []ast.Expr) *ast.CallExpr {
	return &ast.CallExpr{
		Fun:  &ast.SelectorExpr{X: &ast.Ident{Name: pkg}, Sel: &ast.Ident{Name: funcName}},
		Args: args,
	}
}

func buildContextTODO() *ast.CallExpr {
	return &ast.CallExpr{
		Fun: &ast.SelectorExpr{X: &ast.Ident{Name: "context"}, Sel: &ast.Ident{Name: "TODO"}},
	}
}

// ════════════════════════════════════════════════════════════════
// ctx 参数识别
// ════════════════════════════════════════════════════════════════

// hasContextParam 查找函数参数中的 context 来源
// 优先级：精确 context.Context > 实现了 context.Context 接口的类型（如 *echo.Context）
func hasContextParam(funcDecl *ast.FuncDecl, info *types.Info) (string, bool) {
	if funcDecl == nil || funcDecl.Type.Params == nil {
		return "", false
	}
	// 第一轮：精确匹配 context.Context（兼容 golang.org/x/net/context.Context）
	for _, field := range funcDecl.Type.Params.List {
		t := info.TypeOf(field.Type)
		if t != nil && (t.String() == "context.Context" || t.String() == "golang.org/x/net/context.Context") {
			name := "ctx"
			if len(field.Names) > 0 {
				name = field.Names[0].Name
			}
			return name, true
		}
	}
	// 第二轮：查找实现了 context.Context 接口的参数（如 *echo.Context）
	for _, field := range funcDecl.Type.Params.List {
		t := info.TypeOf(field.Type)
		if t != nil && implementsContextInterface(t) {
			name := "c"
			if len(field.Names) > 0 {
				name = field.Names[0].Name
			}
			return name, true
		}
	}
	return "", false
}

func findEnclosingFunc(file *ast.File, pos token.Pos) *ast.FuncDecl {
	var result *ast.FuncDecl
	ast.Inspect(file, func(n ast.Node) bool {
		if fd, ok := n.(*ast.FuncDecl); ok && fd.Body != nil && fd.Body.Pos() <= pos && pos <= fd.Body.End() {
			result = fd
		}
		return true
	})
	return result
}

func funcDeclName(fd *ast.FuncDecl) string {
	if fd == nil {
		return "<顶层>"
	}
	name := fd.Name.Name
	if fd.Recv != nil && len(fd.Recv.List) > 0 {
		var typeName string
		switch rt := fd.Recv.List[0].Type.(type) {
		case *ast.StarExpr:
			if ident, ok := rt.X.(*ast.Ident); ok {
				typeName = "*" + ident.Name
			}
		case *ast.Ident:
			typeName = rt.Name
		}
		if typeName != "" {
			name = "(" + typeName + ")." + name
		}
	}
	return name
}

// getLogPkgAlias 获取 minerva/log 包在当前文件中的引用名称
// 优先返回无别名版本（默认包名），和 removeDuplicateImports 保留策略一致
// 如果只有别名 import，则返回别名
func getLogPkgAlias(file *ast.File) string {
	var aliasName string
	var defaultName string
	checkImport := func(imp *ast.ImportSpec) {
		path := strings.Trim(imp.Path.Value, `"`)
		if path != *logPkg {
			return
		}
		if imp.Name != nil && imp.Name.Name != "" && imp.Name.Name != "_" {
			if aliasName == "" {
				aliasName = imp.Name.Name
			}
		} else {
			if defaultName == "" {
				parts := strings.Split(path, "/")
				defaultName = parts[len(parts)-1]
			}
		}
	}
	for _, imp := range file.Imports {
		checkImport(imp)
	}
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for _, spec := range gd.Specs {
			if imp, ok := spec.(*ast.ImportSpec); ok {
				checkImport(imp)
			}
		}
	}
	// 优先返回别名（代码中实际使用别名标识符）
	if aliasName != "" {
		return aliasName
	}
	if defaultName != "" {
		return defaultName
	}
	return "log"
}

// ════════════════════════════════════════════════════════════════
// scan 模式：扫描 zap.Any 调用
// ════════════════════════════════════════════════════════════════

type zapAnyCall struct {
	File, Key, ValType, Replace string
	Line                        int
}

func runScan() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	calls := scanZapAnyCalls(pkgs)
	printScanReport(calls)
}

func scanZapAnyCalls(pkgs []*packages.Package) []zapAnyCall {
	var calls []zapAnyCall
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			filePath := pkg.Fset.Position(file.Pos()).Filename
			ast.Inspect(file, func(n ast.Node) bool {
				ce, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				sel, ok := ce.Fun.(*ast.SelectorExpr)
				if !ok || sel.Sel.Name != "Any" {
					return true
				}
				ident, ok := sel.X.(*ast.Ident)
				if !ok || !isZapOrLogPkg(ident, pkg.TypesInfo) || len(ce.Args) != 2 {
					return true
				}
				keyStr := "<unknown>"
				if lit, ok := ce.Args[0].(*ast.BasicLit); ok && lit.Kind == token.STRING {
					keyStr = lit.Value
				}
				valType := pkg.TypesInfo.TypeOf(ce.Args[1])
				valTypeStr, replaceFunc := "<unknown>", "Any"
				if valType != nil {
					valTypeStr = valType.String()
					replaceFunc = typeToZapFunc(valType, keyStr)
				}
				calls = append(calls, zapAnyCall{File: filePath, Line: pkg.Fset.Position(ce.Pos()).Line, Key: keyStr, ValType: valTypeStr, Replace: replaceFunc})
				return true
			})
		}
	}
	return calls
}

func printScanReport(calls []zapAnyCall) {
	if len(calls) == 0 {
		fmt.Println("未发现 zap.Any 调用")
		return
	}
	replaceable, keepAny := 0, 0
	replaceCount := make(map[string]int)
	for _, c := range calls {
		replaceCount[c.Replace]++
		if c.Replace != "Any" {
			replaceable++
		} else {
			keepAny++
		}
	}
	fmt.Printf("=== zap.Any 扫描报告 ===\n\n总计: %d, 可替换: %d, 保留 Any: %d\n\n", len(calls), replaceable, keepAny)
	var funcs []string
	for f := range replaceCount {
		funcs = append(funcs, f)
	}
	sort.Strings(funcs)
	for _, f := range funcs {
		mark := ""
		if f == "Any" {
			mark = " (保留)"
		}
		fmt.Printf("  zap.%-12s: %d%s\n", f, replaceCount[f], mark)
	}
	fmt.Println("\n--- 详细 ---")
	sort.Slice(calls, func(i, j int) bool {
		if calls[i].File != calls[j].File {
			return calls[i].File < calls[j].File
		}
		return calls[i].Line < calls[j].Line
	})
	currentFile := ""
	for _, c := range calls {
		if c.File != currentFile {
			currentFile = c.File
			fmt.Printf("\n  %s:\n", currentFile)
		}
		mark := "→"
		if c.Replace == "Any" {
			mark = "≡"
		}
		fmt.Printf("    L%-4d %s zap.%-12s  key=%-20s type=%s\n", c.Line, mark, c.Replace, c.Key, c.ValType)
	}
}

// ════════════════════════════════════════════════════════════════
// replace-zap-any 模式
// ════════════════════════════════════════════════════════════════

func runReplaceZapAny() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	doReplaceZapAny(pkgs)
}

func doReplaceZapAny(pkgs []*packages.Package) {
	calls := scanZapAnyCalls(pkgs)
	var replaceable []zapAnyCall
	for _, c := range calls {
		if c.Replace != "Any" {
			replaceable = append(replaceable, c)
		}
	}
	if len(replaceable) == 0 {
		fmt.Println("✓ 无需替换的 zap.Any 调用")
		return
	}
	fmt.Printf("共 %d 个 zap.Any 可替换（总计 %d 个）\n\n", len(replaceable), len(calls))
	fileMap := make(map[string]bool)
	for _, c := range replaceable {
		fileMap[c.File] = true
	}
	total := 0
	for _, pkg := range pkgs {
		for i, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			if !fileMap[fp] {
				continue
			}
			if replaceZapAnyInFile(pkg, file, i, fp) {
				total++
			}
		}
	}
	fmt.Printf("\n共修改 %d 个文件\n", total)
}

func replaceZapAnyInFile(pkg *packages.Package, file *ast.File, _ int, filePath string) bool {
	// 先清理重复 import
	removeDuplicateImports(file)
	modified, needZap := false, false
	ast.Inspect(file, func(n ast.Node) bool {
		ce, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := ce.Fun.(*ast.SelectorExpr)
		if !ok || sel.Sel.Name != "Any" {
			return true
		}
		ident, ok := sel.X.(*ast.Ident)
		if !ok || !isZapOrLogPkg(ident, pkg.TypesInfo) || len(ce.Args) != 2 {
			return true
		}
		keyStr := ""
		if lit, ok := ce.Args[0].(*ast.BasicLit); ok && lit.Kind == token.STRING {
			keyStr = lit.Value
		}
		valType := pkg.TypesInfo.TypeOf(ce.Args[1])
		if valType == nil {
			return true
		}
		zapFunc, _ := checkNamedType(valType)
		if zapFunc == "" {
			zapFunc = typeToZapFunc(valType, keyStr)
		}
		if zapFunc == "Any" {
			return true
		}
		switchToZap := needZapQualifier(ident.Name, zapFunc)
		if zapFunc == "Error" {
			sel.Sel.Name = "Error"
			ce.Args = []ast.Expr{ce.Args[1]}
		} else {
			sel.Sel.Name = zapFunc
		}
		if switchToZap {
			ident.Name = "zap"
			needZap = true
		}
		modified = true
		return true
	})
	if !modified {
		return false
	}
	if needZap {
		ensureZapImport(file)
	}
	return writeBackFile(pkg.Fset, file, filePath)
}

// ════════════════════════════════════════════════════════════════
// fix-err-deref 模式
// ════════════════════════════════════════════════════════════════

func runFixErrDeref() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	doFixErrDeref(pkgs)
}

func doFixErrDeref(pkgs []*packages.Package) {
	totalReplacements, modifiedFiles := 0, 0
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			if count := fixErrDerefInFile(pkg, file, fp); count > 0 {
				totalReplacements += count
				modifiedFiles++
			}
		}
	}
	if totalReplacements == 0 {
		fmt.Println("✓ 未发现 String(\"err\", X.Error()) 模式")
		return
	}
	fmt.Printf("\n共替换 %d 处（%d 个文件）\n", totalReplacements, modifiedFiles)
}

func fixErrDerefInFile(pkg *packages.Package, file *ast.File, filePath string) int {
	// 先清理重复 import
	removeDuplicateImports(file)
	count, needZap := 0, false
	ast.Inspect(file, func(n ast.Node) bool {
		ce, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := ce.Fun.(*ast.SelectorExpr)
		if !ok || sel.Sel.Name != "String" {
			return true
		}
		ident, ok := sel.X.(*ast.Ident)
		if !ok || !isZapOrLogPkg(ident, pkg.TypesInfo) || len(ce.Args) != 2 {
			return true
		}
		keyLit, ok := ce.Args[0].(*ast.BasicLit)
		if !ok || keyLit.Kind != token.STRING || (keyLit.Value != `"err"` && keyLit.Value != `"error"`) {
			return true
		}
		errCall, ok := ce.Args[1].(*ast.CallExpr)
		if !ok {
			return true
		}
		errSel, ok := errCall.Fun.(*ast.SelectorExpr)
		if !ok || errSel.Sel.Name != "Error" || len(errCall.Args) != 0 {
			return true
		}
		// 替换: String("err", X.Error()) → Error(X)
		sel.Sel.Name = "Error"
		ce.Args = []ast.Expr{errSel.X}
		if ident.Name != "zap" {
			ident.Name = "zap"
			needZap = true
		}
		count++
		return true
	})
	if count == 0 {
		return 0
	}
	if needZap {
		ensureZapImport(file)
	}
	if !writeBackFile(pkg.Fset, file, filePath) {
		return 0
	}
	return count
}

// ════════════════════════════════════════════════════════════════
// scan-err-deref 模式
// ════════════════════════════════════════════════════════════════

type errDerefHazard struct {
	File, CondText, CallText, ErrVar string
	Line                             int
}

func runScanErrDeref() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	var hazards []errDerefHazard
	for _, pkg := range pkgs {
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			hazards = append(hazards, scanErrDerefInFile(pkg.Fset, file, fp)...)
		}
	}
	if len(hazards) == 0 {
		fmt.Println("未发现 err != nil || ... 空指针风险")
		return
	}
	fmt.Printf("=== err.Error() 空指针风险 ===\n\n共 %d 处\n\n", len(hazards))
	sort.Slice(hazards, func(i, j int) bool {
		if hazards[i].File != hazards[j].File {
			return hazards[i].File < hazards[j].File
		}
		return hazards[i].Line < hazards[j].Line
	})
	currentFile := ""
	for _, h := range hazards {
		if h.File != currentFile {
			currentFile = h.File
			fmt.Printf("  %s:\n", currentFile)
		}
		fmt.Printf("    ⚠ L%-4d  %s 可能为 nil（%s）\n", h.Line, h.CallText, h.CondText)
	}
}

func scanErrDerefInFile(fset *token.FileSet, file *ast.File, filePath string) []errDerefHazard {
	var hazards []errDerefHazard
	ast.Inspect(file, func(n ast.Node) bool {
		ifStmt, ok := n.(*ast.IfStmt)
		if !ok {
			return true
		}
		bin, ok := ifStmt.Cond.(*ast.BinaryExpr)
		if !ok || bin.Op != token.LOR {
			return true
		}
		errVar := extractErrNilCheckVar(bin)
		if errVar == "" {
			return true
		}
		hazards = append(hazards, findErrDotErrorCalls(fset, ifStmt.Body, errVar, filePath, bin)...)
		if elseBlock, ok := ifStmt.Else.(*ast.BlockStmt); ok {
			hazards = append(hazards, findErrDotErrorCalls(fset, elseBlock, errVar, filePath, bin)...)
		}
		return true
	})
	return hazards
}

func extractErrNilCheckVar(bin *ast.BinaryExpr) string {
	if name := checkNeqNil(bin.X); name != "" {
		return name
	}
	return checkNeqNil(bin.Y)
}

func checkNeqNil(expr ast.Expr) string {
	bin, ok := expr.(*ast.BinaryExpr)
	if !ok || bin.Op != token.NEQ {
		return ""
	}
	x, xOk := bin.X.(*ast.Ident)
	y, yOk := bin.Y.(*ast.Ident)
	if xOk && yOk && y.Name == "nil" {
		return x.Name
	}
	if xOk && yOk && x.Name == "nil" {
		return y.Name
	}
	return ""
}

func findErrDotErrorCalls(fset *token.FileSet, block *ast.BlockStmt, errVar, filePath string, cond *ast.BinaryExpr) []errDerefHazard {
	var hazards []errDerefHazard
	ast.Inspect(block, func(n ast.Node) bool {
		ce, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := ce.Fun.(*ast.SelectorExpr)
		if !ok || sel.Sel.Name != "Error" || len(ce.Args) != 0 {
			return true
		}
		ident, ok := sel.X.(*ast.Ident)
		if !ok || ident.Name != errVar {
			return true
		}
		pos := fset.Position(ce.Pos())
		condPos := fset.Position(cond.Pos())
		hazards = append(hazards, errDerefHazard{
			File: filePath, Line: pos.Line, ErrVar: errVar,
			CondText: fmt.Sprintf("L%d: ... || ...", condPos.Line),
			CallText: errVar + ".Error()",
		})
		return true
	})
	return hazards
}

// ════════════════════════════════════════════════════════════════
// migrate 模式：遗留日志调用迁移
// ════════════════════════════════════════════════════════════════

// 遗留 API 分类表
var (
	legacyFieldFuncs = map[string]string{
		"Debugd": "Debug", "Infod": "Info", "Warnd": "Warn",
		"Errord": "Error", "Panicd": "Panic", "Fatald": "Fatal", "DPanicd": "DPanic",
	}
	legacyKVFuncs = map[string]string{
		"Debug": "Debug", "Info": "Info", "Warn": "Warn",
		"Error": "Error", "Panic": "Panic", "Fatal": "Fatal", "DPanic": "DPanic",
	}
	legacyFmtFuncs = map[string]string{
		"Debugf": "Debugf", "Infof": "Infof", "Warnf": "Warnf",
		"Errorf": "Errorf", "Panicf": "Panicf", "Fatalf": "Fatalf", "DPanicf": "DPanicf",
	}
	legacyWKVFuncs = map[string]string{
		"WDebug": "Debug", "WInfo": "Info", "WWarn": "Warn",
		"WError": "Error", "WFatal": "Fatal", "WPanic": "Panic",
	}
	legacyWFmtFuncs = map[string]string{
		"WDebugf": "Debugf", "WInfof": "Infof", "WWarnf": "Warnf",
		"WErrorf": "Errorf", "WFatalf": "Fatalf", "WPanicf": "Panicf",
	}
)

type legacyCallInfo struct {
	File, FuncName, TargetName, Category string
	Line, Phase                          int
	IsW                                  bool
	CallExpr                             *ast.CallExpr
	EncFunc                              *ast.FuncDecl
}

func runMigrate() {
	if *phase < 0 || *phase > 3 {
		fmt.Fprintf(os.Stderr, "无效 phase: %d（有效: 0/1/2/3）\n", *phase)
		os.Exit(1)
	}
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	doMigrate(pkgs)
}

func doMigrate(pkgs []*packages.Package) {
	calls := scanLegacyCalls(pkgs)
	if len(calls) == 0 {
		fmt.Println("✓ 未发现遗留日志调用")
		return
	}
	// 按 Phase 过滤
	var target []legacyCallInfo
	for _, c := range calls {
		if *phase == 0 || c.Phase == *phase {
			target = append(target, c)
		}
	}
	if len(target) == 0 {
		fmt.Printf("✓ 未发现 Phase %d 的遗留调用\n", *phase)
		return
	}
	// 统计
	pc := map[int]int{}
	for _, c := range target {
		pc[c.Phase]++
	}
	fmt.Printf("共 %d 个遗留调用（P1:%d P2:%d P3:%d）\n", len(target), pc[1], pc[2], pc[3])

	// 按文件分组
	fileMap := make(map[string][]legacyCallInfo)
	for _, c := range target {
		fileMap[c.File] = append(fileMap[c.File], c)
	}
	totalModified, totalMigrated := 0, 0
	var allWarnings []string
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			fileCalls, ok := fileMap[fp]
			if !ok {
				continue
			}
			count, warnings := migrateFileAST(pkg, file, fp, fileCalls)
			allWarnings = append(allWarnings, warnings...)
			if count > 0 {
				totalMigrated += count
				totalModified++
			}
		}
	}
	if len(allWarnings) > 0 {
		fmt.Println("\n--- 警告 ---")
		for _, w := range allWarnings {
			fmt.Println(w)
		}
	}
	fmt.Printf("\n共迁移 %d 个调用（%d 个文件）\n", totalMigrated, totalModified)
}

func scanLegacyCalls(pkgs []*packages.Package) []legacyCallInfo {
	var calls []legacyCallInfo
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			ast.Inspect(file, func(n ast.Node) bool {
				ce, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				sel, ok := ce.Fun.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				ident, ok := sel.X.(*ast.Ident)
				if !ok || !isMinervaLogPkgExact(ident, pkg.TypesInfo) {
					return true
				}
				p, target, isW, cat := classifyLegacyCall(sel.Sel.Name, ce, pkg.TypesInfo)
				if p == 0 {
					return true
				}
				pos := pkg.Fset.Position(ce.Pos())
				calls = append(calls, legacyCallInfo{
					File: fp, Line: pos.Line, FuncName: sel.Sel.Name, TargetName: target,
					Phase: p, Category: cat, IsW: isW, CallExpr: ce,
					EncFunc: findEnclosingFunc(file, ce.Pos()),
				})
				return true
			})
		}
	}
	return calls
}

func classifyLegacyCall(funcName string, ce *ast.CallExpr, info *types.Info) (int, string, bool, string) {
	if target, ok := legacyFieldFuncs[funcName]; ok {
		return 1, target, false, "field(d后缀)"
	}
	if target, ok := legacyFmtFuncs[funcName]; ok {
		return 3, target, false, "fmt(f后缀)"
	}
	if target, ok := legacyWFmtFuncs[funcName]; ok {
		return 3, target, true, "W-fmt"
	}
	target, isKV := legacyKVFuncs[funcName]
	isW := false
	if !isKV {
		target, isW = legacyWKVFuncs[funcName]
		if !isW {
			return 0, "", false, ""
		}
	}
	// 确定 msg 之后的额外参数
	msgIdx := 0
	if isW {
		msgIdx = 1
	}
	if len(ce.Args) <= msgIdx {
		// 无参数或 W 系列仅有 name，无 msg
		return 1, target, isW, "纯消息"
	}
	extraArgs := ce.Args[msgIdx+1:]
	if len(extraArgs) == 0 {
		return 1, target, isW, "纯消息"
	}
	// 检查 msg 是否为字符串拼接或 fmt.Sprintf
	if msgIdx < len(ce.Args) {
		msgArg := ce.Args[msgIdx]
		if bin, ok := msgArg.(*ast.BinaryExpr); ok && bin.Op == token.ADD {
			return 3, target, isW, "字符串拼接"
		}
		if sprintfCall, ok := msgArg.(*ast.CallExpr); ok {
			if sel, ok := sprintfCall.Fun.(*ast.SelectorExpr); ok {
				if ident, ok := sel.X.(*ast.Ident); ok && ident.Name == "fmt" && sel.Sel.Name == "Sprintf" {
					return 3, target, isW, "fmt.Sprintf"
				}
			}
		}
	}
	// 判断额外参数是纯 zap.Field、裸 KV 还是混合
	allFields := true
	hasField := false
	hasRawKV := false
	for _, arg := range extraArgs {
		if isZapFieldType(arg, info) {
			hasField = true
		} else {
			allFields = false
			hasRawKV = true
		}
	}
	if allFields {
		return 1, target, isW, "已有zap字段"
	}
	if hasField && hasRawKV {
		// 混合参数：zap.Field 和裸 KV 混在一起，需要特殊处理
		return 2, target, isW, "mixed-kv-fields"
	}
	return 2, target, isW, "kv-pairs"
}

func migrateFileAST(pkg *packages.Package, file *ast.File, filePath string, calls []legacyCallInfo) (int, []string) {
	count := 0
	var warnings []string
	needZap := false

	// 迁移前先清理重复 import，确保 logAlias 引用一致
	removeDuplicateImports(file)
	logAlias := getLogPkgAlias(file)

	callMap := make(map[token.Pos]*legacyCallInfo)
	for i := range calls {
		callMap[calls[i].CallExpr.Pos()] = &calls[i]
	}

	ast.Inspect(file, func(n ast.Node) bool {
		ce, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		info, exists := callMap[ce.Pos()]
		if !exists {
			return true
		}
		// 获取 ctx 表达式
		var ctxExpr ast.Expr
		ctxName := ""
		if info.EncFunc != nil {
			ctxName, _ = hasContextParam(info.EncFunc, pkg.TypesInfo)
		}
		if ctxName != "" {
			ctxExpr = &ast.Ident{Name: ctxName}
		}
		// ctxExpr == nil 表示当前函数无 ctx 参数
		if ctxExpr == nil && info.Phase == 3 {
			// Phase 3 (fmt/字符串拼接) 无 ctx 时跳过：
			// log.Errorf / log.Error("msg:"+x) 本身仍可用，无需迁移
			return true
		}
		// 修复注释错位：将 SelectorExpr 内部的注释移到 CallExpr 之前
		// 防止 go/format 将注释插入 "log." 和 ".Error()" 之间
		relocateCommentsBeforeCall(file, ce)
		switch info.Phase {
		case 1:
			migratePhase1(ce, info, logAlias, ctxExpr)
		case 2:
			usedZap, kvWarn := migratePhase2(ce, info, logAlias, ctxExpr, pkg.TypesInfo)
			if usedZap {
				needZap = true
			}
			for _, w := range kvWarn {
				warnings = append(warnings, fmt.Sprintf("  %s:%d: %s", filePath, pkg.Fset.Position(ce.Pos()).Line, w))
			}
		case 3:
			migratePhase3(ce, info, logAlias, ctxExpr)
		}
		count++
		return true
	})

	if count == 0 {
		return 0, warnings
	}
	if needZap {
		ensureZapImport(file)
	}
	if !writeBackFile(pkg.Fset, file, filePath) {
		return 0, warnings
	}
	return count, warnings
}

func migratePhase1(ce *ast.CallExpr, info *legacyCallInfo, logAlias string, ctxExpr ast.Expr) {
	if info.IsW && len(ce.Args) > 0 {
		ce.Args = ce.Args[1:]
	}
	if ctxExpr != nil {
		ce.Fun = buildLogCallExpr(logAlias, ctxExpr, info.TargetName)
	} else {
		// 无 ctx：保持原函数名不变，如 log.Error(msg, field...)
		// log.Error(...interface{}) 已经可以接受 zap.Field（它满足 interface{}）
		ce.Fun = &ast.SelectorExpr{X: &ast.Ident{Name: logAlias}, Sel: &ast.Ident{Name: info.TargetName}}
	}
}

func migratePhase2(ce *ast.CallExpr, info *legacyCallInfo, logAlias string, ctxExpr ast.Expr, typesInfo *types.Info) (bool, []string) {
	var msgExpr ast.Expr
	var kvArgs []ast.Expr
	if info.IsW {
		if len(ce.Args) >= 2 {
			msgExpr, kvArgs = ce.Args[1], ce.Args[2:]
		} else if len(ce.Args) == 1 {
			msgExpr = ce.Args[0]
		}
	} else {
		if len(ce.Args) >= 1 {
			msgExpr, kvArgs = ce.Args[0], ce.Args[1:]
		}
	}

	var fields []ast.Expr
	var warnings []string

	if info.Category == "mixed-kv-fields" {
		// 混合参数模式：逐个判断参数是 zap.Field 还是裸 KV 对
		fields, warnings = convertMixedArgsToFields(kvArgs, typesInfo, logAlias)
	} else {
		fields, warnings = convertKVPairsToFields(kvArgs, typesInfo, logAlias)
	}

	newArgs := []ast.Expr{}
	if msgExpr != nil {
		newArgs = append(newArgs, msgExpr)
	}
	newArgs = append(newArgs, fields...)
	usedZap := false
	for _, f := range fields {
		if se, ok := f.(*ast.CallExpr); ok {
			if sel, ok := se.Fun.(*ast.SelectorExpr); ok {
				if id, ok := sel.X.(*ast.Ident); ok && id.Name == "zap" {
					usedZap = true
					break
				}
			}
		}
	}
	if ctxExpr != nil {
		ce.Fun = buildLogCallExpr(logAlias, ctxExpr, info.TargetName)
	} else {
		// 无 ctx：保持原函数名不变，如 log.Error(msg, field...)
		// log.Error(...interface{}) 已经可以接受 zap.Field（它满足 interface{}）
		ce.Fun = &ast.SelectorExpr{X: &ast.Ident{Name: logAlias}, Sel: &ast.Ident{Name: info.TargetName}}
	}
	ce.Args = newArgs
	return usedZap, warnings
}

func migratePhase3(ce *ast.CallExpr, info *legacyCallInfo, logAlias string, ctxExpr ast.Expr) {
	if ctxExpr == nil {
		panic("migratePhase3 called without ctx; dispatch should skip Phase 3 no-ctx calls")
	}
	sugar := buildMethodCall(buildLCtxCall(logAlias, ctxExpr), "Sugar", nil)
	var method string
	var args []ast.Expr
	_, isFmt := legacyFmtFuncs[info.FuncName]
	_, isWFmt := legacyWFmtFuncs[info.FuncName]
	if isFmt {
		method, args = info.TargetName, ce.Args
	} else if isWFmt {
		method = info.TargetName
		if len(ce.Args) > 0 {
			args = ce.Args[1:]
		}
	} else {
		method = info.TargetName + "w"
		if info.IsW && len(ce.Args) > 0 {
			args = ce.Args[1:]
		} else {
			args = ce.Args
		}
	}
	ce.Fun = &ast.SelectorExpr{X: sugar, Sel: &ast.Ident{Name: method}}
	ce.Args = args
}

func convertKVPairsToFields(kvArgs []ast.Expr, info *types.Info, logAlias string) ([]ast.Expr, []string) {
	var fields []ast.Expr
	var warnings []string
	for i := 0; i+1 < len(kvArgs); i += 2 {
		keyExpr, valExpr := kvArgs[i], kvArgs[i+1]
		keyStr := ""
		if lit, ok := keyExpr.(*ast.BasicLit); ok && lit.Kind == token.STRING {
			keyStr = lit.Value
		}
		valType := info.TypeOf(valExpr)
		zapFunc := "Any"
		if valType != nil {
			zapFunc = typeToZapFunc(valType, keyStr)
		}
		if zapFunc == "Error" {
			fields = append(fields, buildZapCall("zap", "Error", []ast.Expr{valExpr}))
		} else if zapFunc == "NamedError" {
			fields = append(fields, buildZapCall("zap", "NamedError", []ast.Expr{keyExpr, valExpr}))
		} else {
			pkg := logAlias
			if needZapQualifier(logAlias, zapFunc) {
				pkg = "zap"
			}
			fields = append(fields, buildZapCall(pkg, zapFunc, []ast.Expr{keyExpr, valExpr}))
		}
	}
	if len(kvArgs)%2 != 0 {
		warnings = append(warnings, "kv 参数不成对，最后一个值被包装为 zap.Any(\"_orphan\", val)")
		fields = append(fields, buildZapCall("zap", "Any", []ast.Expr{
			&ast.BasicLit{Kind: token.STRING, Value: `"_orphan"`}, kvArgs[len(kvArgs)-1],
		}))
	}
	return fields, warnings
}

// convertMixedArgsToFields 处理混合参数：部分是 zap.Field，部分是裸 KV 对
// 例如 log.Warn("msg", zap.Any("req", in), "key1", val1, "key2", val2)
// 保留已有的 zap.Field，将裸 KV 对转为 zap.Field
func convertMixedArgsToFields(args []ast.Expr, info *types.Info, logAlias string) ([]ast.Expr, []string) {
	var fields []ast.Expr
	var warnings []string
	i := 0
	for i < len(args) {
		// 如果当前参数已经是 zap.Field 类型，直接保留
		if isZapFieldType(args[i], info) {
			fields = append(fields, args[i])
			i++
			continue
		}
		// 否则当作 KV 对处理：当前是 key，下一个是 value
		if i+1 < len(args) {
			keyExpr, valExpr := args[i], args[i+1]
			// 如果下一个也是 zap.Field，说明当前参数是孤立的
			if isZapFieldType(valExpr, info) {
				warnings = append(warnings, "混合参数中孤立值被包装为 zap.Any(\"_orphan\", val)")
				fields = append(fields, buildZapCall("zap", "Any", []ast.Expr{
					&ast.BasicLit{Kind: token.STRING, Value: `"_orphan"`}, keyExpr,
				}))
				i++
				continue
			}
			keyStr := ""
			if lit, ok := keyExpr.(*ast.BasicLit); ok && lit.Kind == token.STRING {
				keyStr = lit.Value
			}
			valType := info.TypeOf(valExpr)
			zapFunc := "Any"
			if valType != nil {
				zapFunc = typeToZapFunc(valType, keyStr)
			}
			if zapFunc == "Error" {
				fields = append(fields, buildZapCall("zap", "Error", []ast.Expr{valExpr}))
			} else if zapFunc == "NamedError" {
				fields = append(fields, buildZapCall("zap", "NamedError", []ast.Expr{keyExpr, valExpr}))
			} else {
				pkg := logAlias
				if needZapQualifier(logAlias, zapFunc) {
					pkg = "zap"
				}
				fields = append(fields, buildZapCall(pkg, zapFunc, []ast.Expr{keyExpr, valExpr}))
			}
			i += 2
		} else {
			// 最后一个孤立参数
			warnings = append(warnings, "混合参数末尾孤立值被包装为 zap.Any(\"_orphan\", val)")
			fields = append(fields, buildZapCall("zap", "Any", []ast.Expr{
				&ast.BasicLit{Kind: token.STRING, Value: `"_orphan"`}, args[i],
			}))
			i++
		}
	}
	return fields, warnings
}

// ════════════════════════════════════════════════════════════════
// report-no-ctx 模式
// ════════════════════════════════════════════════════════════════

type funcReport struct {
	File, FuncName, CtxParam string
	Line                     int
	HasCtx                   bool
	Calls                    []legacyCallInfo
}

func runReportNoCtx() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	calls := scanLegacyCalls(pkgs)
	if len(calls) == 0 {
		fmt.Println("未发现遗留日志调用")
		return
	}
	type fk struct {
		File, Name string
		Line       int
	}
	funcMap := make(map[fk]*funcReport)
	var order []fk
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, c := range calls {
			if c.EncFunc == nil {
				continue
			}
			found := false
			for _, f := range pkg.Syntax {
				if pkg.Fset.Position(f.Pos()).Filename == c.File {
					found = true
					break
				}
			}
			if !found {
				continue
			}
			pos := pkg.Fset.Position(c.EncFunc.Pos())
			key := fk{c.File, funcDeclName(c.EncFunc), pos.Line}
			if _, exists := funcMap[key]; !exists {
				name, has := hasContextParam(c.EncFunc, pkg.TypesInfo)
				funcMap[key] = &funcReport{File: c.File, Line: pos.Line, FuncName: funcDeclName(c.EncFunc), HasCtx: has, CtxParam: name}
				order = append(order, key)
			}
			funcMap[key].Calls = append(funcMap[key].Calls, c)
		}
	}
	var withCtx, withoutCtx []*funcReport
	for _, key := range order {
		r := funcMap[key]
		if r.HasCtx {
			withCtx = append(withCtx, r)
		} else {
			withoutCtx = append(withoutCtx, r)
		}
	}
	ctxCalls, noCtxCalls := 0, 0
	for _, r := range withCtx {
		ctxCalls += len(r.Calls)
	}
	for _, r := range withoutCtx {
		noCtxCalls += len(r.Calls)
	}
	fmt.Printf("=== 上下文分析 ===\n\n总计: %d 个调用, %d 个函数\n", len(calls), len(funcMap))
	fmt.Printf("\n--- 有 ctx（%d 调用, %d 函数）---\n", ctxCalls, len(withCtx))
	sort.Slice(withCtx, func(i, j int) bool {
		if withCtx[i].File != withCtx[j].File {
			return withCtx[i].File < withCtx[j].File
		}
		return withCtx[i].Line < withCtx[j].Line
	})
	cur := ""
	for _, r := range withCtx {
		if r.File != cur {
			cur = r.File
			fmt.Printf("  %s:\n", cur)
		}
		fmt.Printf("    L%-4d %s(%s) — %d 调用 [%s]\n", r.Line, r.FuncName, r.CtxParam, len(r.Calls), fmtPC(r.Calls))
	}
	fmt.Printf("\n--- 无 ctx（%d 调用, %d 函数）→ 跳过自动迁移，需手动处理 ---\n", noCtxCalls, len(withoutCtx))
	sort.Slice(withoutCtx, func(i, j int) bool {
		if withoutCtx[i].File != withoutCtx[j].File {
			return withoutCtx[i].File < withoutCtx[j].File
		}
		return withoutCtx[i].Line < withoutCtx[j].Line
	})
	cur = ""
	for _, r := range withoutCtx {
		if r.File != cur {
			cur = r.File
			fmt.Printf("  %s:\n", cur)
		}
		fmt.Printf("    L%-4d %s — %d 调用 [%s]\n", r.Line, r.FuncName, len(r.Calls), fmtPC(r.Calls))
	}
}

func fmtPC(calls []legacyCallInfo) string {
	pc := map[int]int{}
	for _, c := range calls {
		pc[c.Phase]++
	}
	var parts []string
	for _, p := range []int{1, 2, 3} {
		if n := pc[p]; n > 0 {
			parts = append(parts, fmt.Sprintf("P%d:%d", p, n))
		}
	}
	return strings.Join(parts, " ")
}

// ════════════════════════════════════════════════════════════════
// fix-invoker 模式：invoker 包 → minerva 模块自动迁移
// ════════════════════════════════════════════════════════════════

// invokerPkg 是旧 invoker 包的 import 路径
const invokerPkg = "git.dz11.com/vega/invoker"

// tracePkg 是旧 trace 包的 import 路径
const tracePkg = "git.dz11.com/vega/trace"

// invokerCallRule 定义单个 invoker 函数的迁移规则
type invokerCallRule struct {
	NewPkg      string // 新包的 import 路径
	NewAlias    string // 推荐的 import 别名（空=使用默认包名）
	NewFunc     string // 新的函数调用（如 "Invoker"）
	NeedRewrite bool   // 是否需要特殊重写（如 Hrpc 参数拆分）
	Comment     string // 人工提示（无法自动迁移时输出）
}

// invokerRules 定义所有 invoker.XXX → minerva 的映射规则
var invokerRules = map[string]invokerCallRule{
	"Mysql": {
		NewPkg:   "git.dz11.com/vega/minerva/store/gorm",
		NewAlias: "mgorm",
		NewFunc:  "Invoker",
	},
	"Grpc": {
		NewPkg:  "git.dz11.com/vega/minerva/client/gusty",
		NewFunc: "Invoker",
	},
	"Hrpc": {
		NewPkg:      "git.dz11.com/vega/minerva/client/resty",
		NewFunc:     "Invoker",
		NeedRewrite: true,
	},
	"Redix": {
		NewPkg:   "git.dz11.com/vega/minerva/cache/redix",
		NewAlias: "mredix",
		NewFunc:  "InvokeStub",
	},
	"Mongodb": {
		NewPkg:   "git.dz11.com/vega/minerva/store/mongo",
		NewAlias: "mmongo",
		NewFunc:  "Invoker",
	},
	"Logger": {
		Comment: "invoker.Logger(\"name\") → log.L(ctx)，需手动添加 ctx 参数",
	},
	"MqProducer": {
		NewPkg:   "git.dz11.com/vega/minerva/client/rocketmq",
		NewAlias: "mrocketmq",
		NewFunc:  "InvokerProducer",
	},
	"MqConsumer": {
		NewPkg:   "git.dz11.com/vega/minerva/client/rocketmq",
		NewAlias: "mrocketmq",
		NewFunc:  "InvokerConsumer",
	},
	"MqProducerNew": {
		NewPkg:   "git.dz11.com/vega/minerva/client/rocketmq",
		NewAlias: "mrocketmq",
		NewFunc:  "InvokerProducer",
	},
	"MqConsumerNew": {
		NewPkg:   "git.dz11.com/vega/minerva/client/rocketmq",
		NewAlias: "mrocketmq",
		NewFunc:  "InvokerConsumer",
	},
}

// invokerCallHit 记录一次扫描到的 invoker 调用
type invokerCallHit struct {
	File     string
	Line     int
	FuncName string        // 如 "Mysql"、"Grpc"
	CallExpr *ast.CallExpr // AST 节点
	Rule     invokerCallRule
}

func runFixInvoker() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	doFixInvoker(pkgs)
}

// isInvokerPkg 检查标识符是否引用 git.dz11.com/vega/invoker 包
func isInvokerPkg(ident *ast.Ident, info *types.Info) bool {
	if info == nil {
		return false
	}
	obj := info.ObjectOf(ident)
	if obj == nil {
		return false
	}
	pkgName, ok := obj.(*types.PkgName)
	if !ok {
		return false
	}
	return pkgName.Imported().Path() == invokerPkg
}

// scanInvokerCalls 扫描所有 invoker.XXX(...) 调用
func scanInvokerCalls(pkgs []*packages.Package) []invokerCallHit {
	var hits []invokerCallHit
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			ast.Inspect(file, func(n ast.Node) bool {
				ce, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				sel, ok := ce.Fun.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				ident, ok := sel.X.(*ast.Ident)
				if !ok || !isInvokerPkg(ident, pkg.TypesInfo) {
					return true
				}
				funcName := sel.Sel.Name
				rule, exists := invokerRules[funcName]
				if !exists {
					// 未知的 invoker 函数，记录但标记为仅注释
					rule = invokerCallRule{Comment: "invoker." + funcName + " 无自动迁移规则，需手动处理"}
				}
				pos := pkg.Fset.Position(ce.Pos())
				hits = append(hits, invokerCallHit{
					File: fp, Line: pos.Line, FuncName: funcName,
					CallExpr: ce, Rule: rule,
				})
				return true
			})
		}
	}
	return hits
}

// doFixInvoker 执行 invoker 包迁移
func doFixInvoker(pkgs []*packages.Package) {
	hits := scanInvokerCalls(pkgs)
	if len(hits) == 0 {
		fmt.Println("✓ 未发现 invoker 包调用")
		return
	}

	// 统计
	funcCount := make(map[string]int)
	for _, h := range hits {
		funcCount[h.FuncName]++
	}
	fmt.Printf("共发现 %d 个 invoker 调用：\n", len(hits))
	for fn, cnt := range funcCount {
		fmt.Printf("  invoker.%-18s: %d\n", fn, cnt)
	}
	fmt.Println()

	// 分离：可自动迁移 vs 需手动处理
	var autoHits []invokerCallHit
	var manualHits []invokerCallHit
	for _, h := range hits {
		if h.Rule.NewPkg != "" {
			autoHits = append(autoHits, h)
		} else {
			manualHits = append(manualHits, h)
		}
	}

	// 按文件分组处理可自动迁移的
	if len(autoHits) > 0 {
		fileMap := make(map[string][]invokerCallHit)
		for _, h := range autoHits {
			fileMap[h.File] = append(fileMap[h.File], h)
		}
		totalModified, totalMigrated := 0, 0
		for _, pkg := range pkgs {
			if pkg.TypesInfo == nil {
				continue
			}
			for _, file := range pkg.Syntax {
				fp := pkg.Fset.Position(file.Pos()).Filename
				fileHits, ok := fileMap[fp]
				if !ok {
					continue
				}
				count := fixInvokerInFile(pkg, file, fp, fileHits)
				if count > 0 {
					totalMigrated += count
					totalModified++
				}
			}
		}
		fmt.Printf("\n共自动迁移 %d 个调用（%d 个文件）\n", totalMigrated, totalModified)
	}

	// 输出需手动处理的
	if len(manualHits) > 0 {
		fmt.Println("\n--- 需手动迁移 ---")
		for _, h := range manualHits {
			fmt.Printf("  %s:%d  invoker.%s — %s\n", h.File, h.Line, h.FuncName, h.Rule.Comment)
		}
	}
}

// fixInvokerInFile 在单个文件中替换 invoker 调用
func fixInvokerInFile(pkg *packages.Package, file *ast.File, filePath string, hits []invokerCallHit) int {
	removeDuplicateImports(file)

	// 收集本文件需要的 CallExpr 位置
	hitMap := make(map[token.Pos]*invokerCallHit)
	for i := range hits {
		hitMap[hits[i].CallExpr.Pos()] = &hits[i]
	}

	// 记录需要添加的 import（newPkg → alias）
	needImports := make(map[string]string)
	count := 0

	ast.Inspect(file, func(n ast.Node) bool {
		ce, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		hit, exists := hitMap[ce.Pos()]
		if !exists {
			return true
		}
		rule := hit.Rule

		sel := ce.Fun.(*ast.SelectorExpr)

		if rule.NeedRewrite {
			// Hrpc 特殊处理：invoker.Hrpc("svc.api") → resty.Invoker("svc").R()
			// 参数是 "svc.api" 格式，需要拆分
			rewriteHrpcCall(ce, sel, rule, &needImports)
			count++
			return true
		}

		// 通用替换：invoker.Xxx("name") → newAlias.NewFunc("name")
		alias := rule.NewAlias
		if alias == "" {
			// 从 import 路径提取默认包名
			parts := strings.Split(rule.NewPkg, "/")
			alias = parts[len(parts)-1]
		}
		sel.X.(*ast.Ident).Name = alias
		sel.Sel.Name = rule.NewFunc
		needImports[rule.NewPkg] = rule.NewAlias
		count++
		return true
	})

	if count == 0 {
		return 0
	}

	// 添加新 import
	for pkg, alias := range needImports {
		ensureImportWithAlias(file, pkg, alias)
	}

	// 尝试移除旧 invoker import（如果文件中不再引用）
	removeUnusedInvokerImport(file)

	if !writeBackFile(pkg.Fset, file, filePath) {
		return 0
	}
	return count
}

// rewriteHrpcCall 处理 Hrpc 的特殊参数拆分
// invoker.Hrpc("svc.api") → resty.Invoker("svc").R()
// 旧 API 返回 *resty.Request（已设置好 URL 和 Method），新 API 需要在后续 .Get/.Post 中传路径
// 由于调用链在 AST 中位于上层节点，这里只替换 invoker.Hrpc("svc.api") 为 resty.Invoker("svc").R()
// 并输出提示让用户手动调整 API 路径
func rewriteHrpcCall(ce *ast.CallExpr, sel *ast.SelectorExpr, rule invokerCallRule, needImports *map[string]string) {
	alias := "resty"
	(*needImports)[rule.NewPkg] = ""

	// 解析参数 "svc.api" → svc, api
	svcName := ""
	apiName := ""
	if len(ce.Args) > 0 {
		if lit, ok := ce.Args[0].(*ast.BasicLit); ok && lit.Kind == token.STRING {
			val := strings.Trim(lit.Value, `"`)
			parts := strings.SplitN(val, ".", 2)
			svcName = parts[0]
			if len(parts) > 1 {
				apiName = parts[1]
			}
		}
	}

	if svcName == "" {
		// 无法解析参数，保持原样并标记
		fmt.Fprintf(os.Stderr, "⚠ Hrpc 参数非字符串字面量，需手动迁移\n")
		return
	}

	// 构建 resty.Invoker("svc").R()
	invokerCall := &ast.CallExpr{
		Fun: &ast.SelectorExpr{
			X:   &ast.Ident{Name: alias},
			Sel: &ast.Ident{Name: "Invoker"},
		},
		Args: []ast.Expr{
			&ast.BasicLit{Kind: token.STRING, Value: `"` + svcName + `"`},
		},
	}
	rCall := &ast.CallExpr{
		Fun: &ast.SelectorExpr{X: invokerCall, Sel: &ast.Ident{Name: "R"}},
	}

	// 替换原 CallExpr 的内容为 resty.Invoker("svc").R()
	// 把外层 ce 替换成 rCall（通过修改 ce 的字段实现原地替换）
	ce.Fun = rCall.Fun
	ce.Args = rCall.Args

	if apiName != "" {
		fmt.Fprintf(os.Stderr, "  提示: invoker.Hrpc(\"%s.%s\") → resty.Invoker(\"%s\").R()...（需手动在 .Get/.Post 中添加 \"/%s\" 路径）\n",
			svcName, apiName, svcName, apiName)
	}
}

// ensureImportWithAlias 添加 import，支持指定别名
func ensureImportWithAlias(file *ast.File, importPath string, alias string) {
	quoted := `"` + importPath + `"`
	// 检查是否已存在
	for _, imp := range file.Imports {
		if imp.Path.Value == quoted {
			return
		}
	}
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		for _, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if ok && imp.Path.Value == quoted {
				return
			}
		}
	}
	spec := &ast.ImportSpec{Path: &ast.BasicLit{Kind: token.STRING, Value: quoted}}
	if alias != "" {
		spec.Name = &ast.Ident{Name: alias}
	}
	for _, decl := range file.Decls {
		if gd, ok := decl.(*ast.GenDecl); ok && gd.Tok == token.IMPORT {
			gd.Specs = append(gd.Specs, spec)
			file.Imports = append(file.Imports, spec)
			return
		}
	}
	gd := &ast.GenDecl{Tok: token.IMPORT, Lparen: 1, Specs: []ast.Spec{spec}}
	file.Decls = append([]ast.Decl{gd}, file.Decls...)
	file.Imports = append(file.Imports, spec)
}

// removeUnusedInvokerImport 移除不再使用的 invoker import
// 检查文件中是否还有 SelectorExpr 引用 invoker 包标识符
func removeUnusedInvokerImport(file *ast.File) {
	// 找到 invoker import 的别名
	var invokerAlias string
	for _, imp := range file.Imports {
		path := strings.Trim(imp.Path.Value, `"`)
		if path == invokerPkg {
			if imp.Name != nil && imp.Name.Name != "" && imp.Name.Name != "_" {
				invokerAlias = imp.Name.Name
			} else {
				invokerAlias = "invoker"
			}
			break
		}
	}
	if invokerAlias == "" {
		return
	}

	// 检查是否还有代码引用这个别名
	used := false
	ast.Inspect(file, func(n ast.Node) bool {
		if used {
			return false
		}
		sel, ok := n.(*ast.SelectorExpr)
		if !ok {
			return true
		}
		ident, ok := sel.X.(*ast.Ident)
		if ok && ident.Name == invokerAlias {
			used = true
			return false
		}
		return true
	})

	if used {
		return
	}

	// 移除 invoker import（包括 _ "invoker" 空导入）
	quoted := `"` + invokerPkg + `"`
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		var newSpecs []ast.Spec
		for _, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if ok && imp.Path.Value == quoted {
				continue // 移除
			}
			newSpecs = append(newSpecs, spec)
		}
		gd.Specs = newSpecs
	}
	// 同步 file.Imports
	var newImports []*ast.ImportSpec
	for _, imp := range file.Imports {
		if imp.Path.Value != quoted {
			newImports = append(newImports, imp)
		}
	}
	file.Imports = newImports
}

// countInvokerCalls 统计残留 invoker 调用数（用于 check 模式）
func countInvokerCalls(pkgs []*packages.Package) int {
	return len(scanInvokerCalls(pkgs))
}

// ════════════════════════════════════════════════════════════════
// retire-trace 模式：移除 vega/trace 代码
// ════════════════════════════════════════════════════════════════

// runRetireTrace 是 retire-trace 模式的入口
func runRetireTrace() {
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	doRetireTrace(pkgs)
}

// doRetireTrace 执行 trace 代码移除
// 处理模式：
//
//	span := trace.Default().Start("opName", ctx)   → 删除
//	defer span.Finish()                             → 删除
//	span.Finish()                                   → 删除
//	span.Context()                                  → ctx（使用函数的原始 ctx 参数名）
//	import "git.dz11.com/vega/trace"                → 删除（无其他引用时）
func doRetireTrace(pkgs []*packages.Package) {
	// 扫描所有包含 trace import 的文件
	type traceFile struct {
		pkg  *packages.Package
		file *ast.File
		path string
	}
	var files []traceFile
	for _, pkg := range pkgs {
		for _, file := range pkg.Syntax {
			fp := pkg.Fset.Position(file.Pos()).Filename
			if hasTraceImport(file) {
				files = append(files, traceFile{pkg, file, fp})
			}
		}
	}

	if len(files) == 0 {
		fmt.Println("✓ 未发现 vega/trace import")
		return
	}

	fmt.Printf("共发现 %d 个文件引用 vega/trace\n\n", len(files))

	totalModified := 0
	totalRemoved := 0
	var warnings []string

	for _, tf := range files {
		removed, warns := retireTraceInFile(tf.pkg, tf.file, tf.path)
		if removed > 0 {
			totalModified++
			totalRemoved += removed
		}
		warnings = append(warnings, warns...)
	}

	fmt.Printf("\n共处理 %d 个文件，移除 %d 处 trace 代码\n", totalModified, totalRemoved)
	if len(warnings) > 0 {
		fmt.Println("\n--- 警告 ---")
		for _, w := range warnings {
			fmt.Println(w)
		}
	}
}

// hasTraceImport 检查文件是否 import 了 vega/trace
func hasTraceImport(file *ast.File) bool {
	for _, imp := range file.Imports {
		path := strings.Trim(imp.Path.Value, `"`)
		if path == tracePkg {
			return true
		}
	}
	return false
}

// getTraceAlias 获取 trace 包在文件中使用的标识符名
func getTraceAlias(file *ast.File) string {
	for _, imp := range file.Imports {
		path := strings.Trim(imp.Path.Value, `"`)
		if path == tracePkg {
			if imp.Name != nil && imp.Name.Name != "" && imp.Name.Name != "_" {
				return imp.Name.Name
			}
			return "trace"
		}
	}
	return ""
}

// traceSpanInfo 记录一个 trace span 变量的信息
type traceSpanInfo struct {
	varName string // span 变量名
	ctxName string // 原始 ctx 参数名
}

// retireTraceInFile 在单个文件中移除所有 trace 相关代码
// 返回移除的代码数量和警告列表
func retireTraceInFile(pkg *packages.Package, file *ast.File, filePath string) (int, []string) {
	traceAlias := getTraceAlias(file)
	if traceAlias == "" {
		return 0, nil
	}

	// 第一步：扫描所有 span 变量名及其对应的 ctx 参数名
	// 模式：span := trace.Default().Start("opName", ctx)
	// 其中 span 是赋值的左值，ctx 是第二个参数
	spanMap := make(map[string]traceSpanInfo) // varName → traceSpanInfo

	// 记录需要删除的语句位置（通过在 AST 中标记）
	type stmtAction int
	const (
		actionDelete  stmtAction = iota // 删除整条语句
		actionReplace                   // 替换 span.Context() → ctx
	)

	// 用 Pos 来标记需要删除的节点
	deleteStmts := make(map[token.Pos]bool) // AssignStmt/ExprStmt 的 Pos → 删除
	var warnings []string
	count := 0

	// 第一遍：找到所有 span := trace.Default().Start(...) 赋值
	ast.Inspect(file, func(n ast.Node) bool {
		assign, ok := n.(*ast.AssignStmt)
		if !ok {
			return true
		}
		// 匹配: span := trace.Default().Start("opName", ctx)
		if len(assign.Rhs) != 1 || len(assign.Lhs) != 1 {
			return true
		}
		call, ok := assign.Rhs[0].(*ast.CallExpr)
		if !ok {
			return true
		}
		// 检查是否是 trace.Default().Start(...)
		if !isTraceDefaultStart(call, traceAlias) {
			return true
		}

		// 提取 span 变量名
		lhsIdent, ok := assign.Lhs[0].(*ast.Ident)
		if !ok {
			return true
		}
		spanVarName := lhsIdent.Name

		// 提取 ctx 参数名（Start 的第二个参数）
		ctxName := "ctx" // 默认
		if len(call.Args) >= 2 {
			if ctxIdent, ok := call.Args[1].(*ast.Ident); ok {
				ctxName = ctxIdent.Name
			}
		}

		spanMap[spanVarName] = traceSpanInfo{varName: spanVarName, ctxName: ctxName}
		deleteStmts[assign.Pos()] = true
		count++
		return true
	})

	if len(spanMap) == 0 {
		// 文件有 trace import 但没有找到 trace.Default().Start 模式
		// 可能是其他用法，输出警告
		warnings = append(warnings, fmt.Sprintf("⚠ %s: 有 trace import 但未匹配 trace.Default().Start() 模式，需手动检查", filePath))
		return 0, warnings
	}

	// 第二遍：标记 defer span.Finish() 和 span.Finish() 语句为删除
	// 同时处理 defer func() { ...; span.Finish() }() 中的 span.Finish()
	ast.Inspect(file, func(n ast.Node) bool {
		switch stmt := n.(type) {
		case *ast.DeferStmt:
			// defer span.Finish()
			if isSpanFinishCall(stmt.Call, spanMap) {
				deleteStmts[stmt.Pos()] = true
				count++
				return false
			}
			// defer func() { ...; span.Finish() }() — 需要从闭包体中删除 span.Finish()
			if funcLit, ok := stmt.Call.Fun.(*ast.FuncLit); ok {
				removeSpanFinishFromBlock(funcLit.Body, spanMap, deleteStmts, &count)
			}
		case *ast.ExprStmt:
			// span.Finish() 作为独立语句
			if call, ok := stmt.X.(*ast.CallExpr); ok && isSpanFinishCall(call, spanMap) {
				deleteStmts[stmt.Pos()] = true
				count++
			}
		}
		return true
	})

	// 第三遍：替换 span.Context() → 对应的 ctx 变量名
	ast.Inspect(file, func(n ast.Node) bool {
		call, ok := n.(*ast.CallExpr)
		if !ok {
			return true
		}
		sel, ok := call.Fun.(*ast.SelectorExpr)
		if !ok || sel.Sel.Name != "Context" || len(call.Args) != 0 {
			return true
		}
		ident, ok := sel.X.(*ast.Ident)
		if !ok {
			return true
		}
		info, exists := spanMap[ident.Name]
		if !exists {
			return true
		}
		// 将 span.Context() 调用替换为 ctx 标识符
		// 通过在父节点中替换实现：这里我们修改 AST 节点使其变为一个简单的 Ident
		// 技巧：修改 SelectorExpr 的 X 为 ctx，Sel 不变——
		// 但更好的做法是记录下来在写回阶段处理
		// 这里用一种 hack：把调用表达式的 Fun 改为一个 Ident
		// 但 CallExpr 包裹 Ident 会变成函数调用 ctx()，不对
		// 正确做法：需要在父级替换 CallExpr 为 Ident
		// 使用标记位，在后续 AST 遍历中替换
		_ = info
		count++
		return true
	})

	// 为了正确替换 span.Context()（CallExpr → Ident），需要在语句级别替换
	// 使用 astutil 风格的遍历：遍历所有 BlockStmt，替换其中的表达式
	replaceSpanContextInFile(file, spanMap)

	// 第四遍：从 BlockStmt 中删除被标记的语句
	removeMarkedStmts(file, deleteStmts)

	// 第五遍：移除 trace import（如无其他引用）
	removeImportByPath(file, tracePkg)

	// 写回文件
	if writeBackFile(pkg.Fset, file, filePath) {
		return count, warnings
	}
	return 0, warnings
}

// isTraceDefaultStart 检查调用是否是 trace.Default().Start(...)
// 完整模式: trace.Default().Start("opName", ctx)
func isTraceDefaultStart(call *ast.CallExpr, traceAlias string) bool {
	// call.Fun 应该是 SelectorExpr: XXX.Start
	sel, ok := call.Fun.(*ast.SelectorExpr)
	if !ok || sel.Sel.Name != "Start" {
		return false
	}
	// sel.X 应该是 CallExpr: trace.Default()
	defaultCall, ok := sel.X.(*ast.CallExpr)
	if !ok {
		return false
	}
	defaultSel, ok := defaultCall.Fun.(*ast.SelectorExpr)
	if !ok || defaultSel.Sel.Name != "Default" {
		return false
	}
	// defaultSel.X 应该是 Ident: trace
	ident, ok := defaultSel.X.(*ast.Ident)
	if !ok || ident.Name != traceAlias {
		return false
	}
	return true
}

// isSpanFinishCall 检查调用是否是 span.Finish()（span 在已知的 spanMap 中）
func isSpanFinishCall(call *ast.CallExpr, spanMap map[string]traceSpanInfo) bool {
	sel, ok := call.Fun.(*ast.SelectorExpr)
	if !ok || sel.Sel.Name != "Finish" || len(call.Args) != 0 {
		return false
	}
	ident, ok := sel.X.(*ast.Ident)
	if !ok {
		return false
	}
	_, exists := spanMap[ident.Name]
	return exists
}

// removeSpanFinishFromBlock 从闭包的 BlockStmt 中移除 span.Finish() 语句
// 用于处理 defer func() { ...; span.Finish() }() 模式
func removeSpanFinishFromBlock(block *ast.BlockStmt, spanMap map[string]traceSpanInfo, deleteStmts map[token.Pos]bool, count *int) {
	if block == nil {
		return
	}
	var newList []ast.Stmt
	for _, stmt := range block.List {
		if exprStmt, ok := stmt.(*ast.ExprStmt); ok {
			if call, ok := exprStmt.X.(*ast.CallExpr); ok && isSpanFinishCall(call, spanMap) {
				*count++
				continue // 跳过，不加入 newList
			}
		}
		newList = append(newList, stmt)
	}
	block.List = newList
}

// replaceSpanContextInFile 将文件中所有 span.Context() 调用替换为对应的 ctx 标识符
func replaceSpanContextInFile(file *ast.File, spanMap map[string]traceSpanInfo) {
	// 遍历所有函数声明和函数字面量中的语句
	ast.Inspect(file, func(n ast.Node) bool {
		switch node := n.(type) {
		case *ast.BlockStmt:
			replaceSpanContextInBlock(node, spanMap)
		}
		return true
	})
}

// replaceSpanContextInBlock 在 BlockStmt 中递归替换 span.Context() 为 ctx
func replaceSpanContextInBlock(block *ast.BlockStmt, spanMap map[string]traceSpanInfo) {
	if block == nil {
		return
	}
	for i, stmt := range block.List {
		block.List[i] = replaceSpanContextInStmt(stmt, spanMap)
	}
}

// replaceSpanContextInStmt 在语句中替换 span.Context() 为 ctx
// 返回替换后的语句（通常是同一个语句，内部表达式被修改）
func replaceSpanContextInStmt(stmt ast.Stmt, spanMap map[string]traceSpanInfo) ast.Stmt {
	// 递归处理语句中所有表达式
	replaceSpanContextInNode(stmt, spanMap)
	return stmt
}

// replaceSpanContextInNode 递归替换 AST 节点中的 span.Context() 调用为 ctx 标识符
// 这是核心替换函数：遍历所有子节点，如果是 CallExpr 且匹配 span.Context()，
// 则在父节点中将该 CallExpr 替换为 Ident(ctx)
func replaceSpanContextInNode(n ast.Node, spanMap map[string]traceSpanInfo) {
	if n == nil {
		return
	}
	// 替换策略：遍历所有包含表达式列表的节点类型，
	// 对每个表达式检查是否为 span.Context() 调用，若是则替换为 Ident

	switch node := n.(type) {
	case *ast.CallExpr:
		// 替换参数中的 span.Context()
		for i, arg := range node.Args {
			if replaced := tryReplaceSpanContext(arg, spanMap); replaced != nil {
				node.Args[i] = replaced
			} else {
				replaceSpanContextInNode(arg, spanMap)
			}
		}
		// 替换函数部分（虽然不太常见）
		if replaced := tryReplaceSpanContext(node.Fun, spanMap); replaced != nil {
			node.Fun = replaced
		} else {
			replaceSpanContextInNode(node.Fun, spanMap)
		}
	case *ast.AssignStmt:
		for i, rhs := range node.Rhs {
			if replaced := tryReplaceSpanContext(rhs, spanMap); replaced != nil {
				node.Rhs[i] = replaced
			} else {
				replaceSpanContextInNode(rhs, spanMap)
			}
		}
		for i, lhs := range node.Lhs {
			if replaced := tryReplaceSpanContext(lhs, spanMap); replaced != nil {
				node.Lhs[i] = replaced
			} else {
				replaceSpanContextInNode(lhs, spanMap)
			}
		}
	case *ast.ReturnStmt:
		for i, result := range node.Results {
			if replaced := tryReplaceSpanContext(result, spanMap); replaced != nil {
				node.Results[i] = replaced
			} else {
				replaceSpanContextInNode(result, spanMap)
			}
		}
	case *ast.ExprStmt:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.DeferStmt:
		replaceSpanContextInNode(node.Call, spanMap)
	case *ast.GoStmt:
		replaceSpanContextInNode(node.Call, spanMap)
	case *ast.IfStmt:
		if node.Init != nil {
			replaceSpanContextInNode(node.Init, spanMap)
		}
		if node.Cond != nil {
			if replaced := tryReplaceSpanContext(node.Cond, spanMap); replaced != nil {
				node.Cond = replaced
			} else {
				replaceSpanContextInNode(node.Cond, spanMap)
			}
		}
		if node.Body != nil {
			replaceSpanContextInBlock(node.Body, spanMap)
		}
		if node.Else != nil {
			replaceSpanContextInNode(node.Else, spanMap)
		}
	case *ast.ForStmt:
		if node.Init != nil {
			replaceSpanContextInNode(node.Init, spanMap)
		}
		if node.Cond != nil {
			if replaced := tryReplaceSpanContext(node.Cond, spanMap); replaced != nil {
				node.Cond = replaced
			} else {
				replaceSpanContextInNode(node.Cond, spanMap)
			}
		}
		if node.Post != nil {
			replaceSpanContextInNode(node.Post, spanMap)
		}
		if node.Body != nil {
			replaceSpanContextInBlock(node.Body, spanMap)
		}
	case *ast.RangeStmt:
		if node.X != nil {
			if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
				node.X = replaced
			} else {
				replaceSpanContextInNode(node.X, spanMap)
			}
		}
		if node.Body != nil {
			replaceSpanContextInBlock(node.Body, spanMap)
		}
	case *ast.SwitchStmt:
		if node.Init != nil {
			replaceSpanContextInNode(node.Init, spanMap)
		}
		if node.Tag != nil {
			if replaced := tryReplaceSpanContext(node.Tag, spanMap); replaced != nil {
				node.Tag = replaced
			} else {
				replaceSpanContextInNode(node.Tag, spanMap)
			}
		}
		if node.Body != nil {
			for _, cc := range node.Body.List {
				if caseClause, ok := cc.(*ast.CaseClause); ok {
					for i, expr := range caseClause.List {
						if replaced := tryReplaceSpanContext(expr, spanMap); replaced != nil {
							caseClause.List[i] = replaced
						} else {
							replaceSpanContextInNode(expr, spanMap)
						}
					}
					for i, stmt := range caseClause.Body {
						caseClause.Body[i] = replaceSpanContextInStmt(stmt, spanMap)
					}
				}
			}
		}
	case *ast.SelectStmt:
		if node.Body != nil {
			for _, cc := range node.Body.List {
				if commClause, ok := cc.(*ast.CommClause); ok {
					if commClause.Comm != nil {
						replaceSpanContextInNode(commClause.Comm, spanMap)
					}
					for i, stmt := range commClause.Body {
						commClause.Body[i] = replaceSpanContextInStmt(stmt, spanMap)
					}
				}
			}
		}
	case *ast.BlockStmt:
		replaceSpanContextInBlock(node, spanMap)
	case *ast.SelectorExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.IndexExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
		if replaced := tryReplaceSpanContext(node.Index, spanMap); replaced != nil {
			node.Index = replaced
		} else {
			replaceSpanContextInNode(node.Index, spanMap)
		}
	case *ast.SliceExpr:
		if node.X != nil {
			if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
				node.X = replaced
			} else {
				replaceSpanContextInNode(node.X, spanMap)
			}
		}
	case *ast.CompositeLit:
		for i, elt := range node.Elts {
			if replaced := tryReplaceSpanContext(elt, spanMap); replaced != nil {
				node.Elts[i] = replaced
			} else {
				replaceSpanContextInNode(elt, spanMap)
			}
		}
	case *ast.KeyValueExpr:
		if replaced := tryReplaceSpanContext(node.Value, spanMap); replaced != nil {
			node.Value = replaced
		} else {
			replaceSpanContextInNode(node.Value, spanMap)
		}
	case *ast.UnaryExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.BinaryExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
		if replaced := tryReplaceSpanContext(node.Y, spanMap); replaced != nil {
			node.Y = replaced
		} else {
			replaceSpanContextInNode(node.Y, spanMap)
		}
	case *ast.ParenExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.TypeAssertExpr:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.SendStmt:
		if replaced := tryReplaceSpanContext(node.Chan, spanMap); replaced != nil {
			node.Chan = replaced
		} else {
			replaceSpanContextInNode(node.Chan, spanMap)
		}
		if replaced := tryReplaceSpanContext(node.Value, spanMap); replaced != nil {
			node.Value = replaced
		} else {
			replaceSpanContextInNode(node.Value, spanMap)
		}
	case *ast.IncDecStmt:
		if replaced := tryReplaceSpanContext(node.X, spanMap); replaced != nil {
			node.X = replaced
		} else {
			replaceSpanContextInNode(node.X, spanMap)
		}
	case *ast.FuncLit:
		if node.Body != nil {
			replaceSpanContextInBlock(node.Body, spanMap)
		}
	case *ast.FuncDecl:
		if node.Body != nil {
			replaceSpanContextInBlock(node.Body, spanMap)
		}
	}
}

// tryReplaceSpanContext 检查表达式是否是 span.Context() 调用
// 如果是，返回替换后的 Ident 节点；否则返回 nil
func tryReplaceSpanContext(expr ast.Expr, spanMap map[string]traceSpanInfo) ast.Expr {
	call, ok := expr.(*ast.CallExpr)
	if !ok {
		return nil
	}
	sel, ok := call.Fun.(*ast.SelectorExpr)
	if !ok || sel.Sel.Name != "Context" || len(call.Args) != 0 {
		return nil
	}
	ident, ok := sel.X.(*ast.Ident)
	if !ok {
		return nil
	}
	info, exists := spanMap[ident.Name]
	if !exists {
		return nil
	}
	// 创建替换的 Ident 节点，保留原始位置信息
	return &ast.Ident{
		NamePos: call.Pos(),
		Name:    info.ctxName,
	}
}

// removeMarkedStmts 从文件的所有 BlockStmt 中移除被标记删除的语句
func removeMarkedStmts(file *ast.File, deleteStmts map[token.Pos]bool) {
	ast.Inspect(file, func(n ast.Node) bool {
		block, ok := n.(*ast.BlockStmt)
		if !ok {
			return true
		}
		var newList []ast.Stmt
		for _, stmt := range block.List {
			if deleteStmts[stmt.Pos()] {
				continue
			}
			newList = append(newList, stmt)
		}
		block.List = newList
		return true
	})
}

// removeImportByPath 从文件中移除指定路径的 import
func removeImportByPath(file *ast.File, importPath string) {
	quoted := `"` + importPath + `"`

	// 从 GenDecl 中移除
	for _, decl := range file.Decls {
		gd, ok := decl.(*ast.GenDecl)
		if !ok || gd.Tok != token.IMPORT {
			continue
		}
		var newSpecs []ast.Spec
		for _, spec := range gd.Specs {
			imp, ok := spec.(*ast.ImportSpec)
			if ok && imp.Path.Value == quoted {
				continue // 移除
			}
			newSpecs = append(newSpecs, spec)
		}
		gd.Specs = newSpecs
	}

	// 同步 file.Imports
	var newImports []*ast.ImportSpec
	for _, imp := range file.Imports {
		if imp.Path.Value != quoted {
			newImports = append(newImports, imp)
		}
	}
	file.Imports = newImports
}

// countTraceCalls 统计残留 trace 相关代码数量（用于 check 模式）
func countTraceCalls(pkgs []*packages.Package) int {
	count := 0
	for _, pkg := range pkgs {
		for _, file := range pkg.Syntax {
			if !hasTraceImport(file) {
				continue
			}
			traceAlias := getTraceAlias(file)
			if traceAlias == "" {
				continue
			}
			// 统计 trace.Default().Start(...) 调用
			ast.Inspect(file, func(n ast.Node) bool {
				call, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				if isTraceDefaultStart(call, traceAlias) {
					count++
				}
				return true
			})
		}
	}
	return count
}

// ════════════════════════════════════════════════════════════════
// all 模式：组合管道
// ════════════════════════════════════════════════════════════════

func runAll() {
	fmt.Println("=== logmigrate: 一键迁移 ===")
	fmt.Printf("目录: %s\n\n", *dir)

	fmt.Println("[1/5] 加载包...")
	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("已加载 %d 个包\n\n", len(pkgs))

	fmt.Println("[2/5] invoker 包迁移...")
	doFixInvoker(pkgs)
	fmt.Println()

	fmt.Println("[重新加载...]")
	pkgs, err = loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "重新加载失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Println("\n[3/5] 遗留日志迁移...")
	saved := *phase
	*phase = 0
	doMigrate(pkgs)
	*phase = saved
	fmt.Println()

	fmt.Println("[重新加载...]")
	pkgs, err = loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "重新加载失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Println("\n[4/5] zap.Any 类型特化...")
	doReplaceZapAny(pkgs)
	fmt.Println()

	fmt.Println("[重新加载...]")
	pkgs, err = loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "重新加载失败: %v\n", err)
		os.Exit(1)
	}

	fmt.Println("\n[5/5] err.Error() 安全修复...")
	doFixErrDeref(pkgs)

	fmt.Println("\n=== 完成 ===")
	fmt.Println("建议: goimports -w ./" + *dir + "/... && go build ./...")
}

// ════════════════════════════════════════════════════════════════
// check 模式：验证
// ════════════════════════════════════════════════════════════════

func runCheck() {
	fmt.Println("=== logmigrate: 迁移验证 ===")
	fmt.Printf("目录: %s\n\n", *dir)

	pkgs, err := loadPackages(*dir)
	if err != nil {
		fmt.Fprintf(os.Stderr, "错误: %v\n", err)
		os.Exit(1)
	}

	allPassed := true
	totalIssues := 0

	// 检查 1：遗留调用
	fmt.Print("[1/6] 遗留日志调用... ")
	legacy := scanLegacyCalls(pkgs)
	if len(legacy) == 0 {
		fmt.Println("✓")
	} else {
		allPassed = false
		totalIssues += len(legacy)
		fmt.Printf("✗ %d 个\n", len(legacy))
		limit := min(10, len(legacy))
		for _, c := range legacy[:limit] {
			fmt.Printf("    %s:%d  log.%s (P%d)\n", c.File, c.Line, c.FuncName, c.Phase)
		}
		if len(legacy) > 10 {
			fmt.Printf("    ... 还有 %d 个\n", len(legacy)-10)
		}
	}

	// 检查 2：zap.Any
	fmt.Print("[2/6] zap.Any 可特化... ")
	anyCalls := scanZapAnyCalls(pkgs)
	var replAny []zapAnyCall
	for _, c := range anyCalls {
		if c.Replace != "Any" {
			replAny = append(replAny, c)
		}
	}
	if len(replAny) == 0 {
		fmt.Printf("✓（%d 个均为复合类型）\n", len(anyCalls))
	} else {
		allPassed = false
		totalIssues += len(replAny)
		fmt.Printf("✗ %d/%d 可替换\n", len(replAny), len(anyCalls))
		limit := min(10, len(replAny))
		for _, c := range replAny[:limit] {
			fmt.Printf("    %s:%d  → zap.%s\n", c.File, c.Line, c.Replace)
		}
	}

	// 检查 3：err.Error()
	fmt.Print("[3/6] String(\"err\", err.Error())... ")
	errCount := countErrDerefPatterns(pkgs)
	if errCount == 0 {
		fmt.Println("✓")
	} else {
		allPassed = false
		totalIssues += errCount
		fmt.Printf("✗ %d 处\n", errCount)
	}

	// 检查 4：空指针风险
	fmt.Print("[4/6] err != nil || 空指针... ")
	var hazards []errDerefHazard
	for _, pkg := range pkgs {
		for _, file := range pkg.Syntax {
			hazards = append(hazards, scanErrDerefInFile(pkg.Fset, file, pkg.Fset.Position(file.Pos()).Filename)...)
		}
	}
	if len(hazards) == 0 {
		fmt.Println("✓")
	} else {
		fmt.Printf("⚠ %d 处（需人工判断）\n", len(hazards))
	}

	// 检查 5：log.Log("name").XXX() 链式调用（禁止模式）
	fmt.Print("[5/6] log.Log() 链式调用... ")
	chainCount := countLogChainCalls(pkgs)
	if chainCount == 0 {
		fmt.Println("✓")
	} else {
		allPassed = false
		totalIssues += chainCount
		fmt.Printf("✗ %d 处（需手动迁移为 log.L(ctx).XXX）\n", chainCount)
	}

	// 检查 6：invoker 包残留调用
	fmt.Print("[6/6] invoker 包残留... ")
	invokerCount := countInvokerCalls(pkgs)
	if invokerCount == 0 {
		fmt.Println("✓")
	} else {
		allPassed = false
		totalIssues += invokerCount
		fmt.Printf("✗ %d 处（运行 -mode=fix-invoker 自动迁移）\n", invokerCount)
	}

	fmt.Println()
	if allPassed {
		fmt.Println("═══════════════════════════")
		fmt.Println("  ✓ 全部通过，迁移完成！")
		fmt.Println("═══════════════════════════")
	} else {
		fmt.Println("═══════════════════════════")
		fmt.Printf("  ✗ %d 个问题\n", totalIssues)
		fmt.Println("═══════════════════════════")
		fmt.Println("\n修复: go run ./cmd/logmigrate -mode=all -dir=" + *dir)
		os.Exit(1)
	}
}

func countErrDerefPatterns(pkgs []*packages.Package) int {
	count := 0
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			ast.Inspect(file, func(n ast.Node) bool {
				ce, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				sel, ok := ce.Fun.(*ast.SelectorExpr)
				if !ok || sel.Sel.Name != "String" {
					return true
				}
				ident, ok := sel.X.(*ast.Ident)
				if !ok || !isZapOrLogPkg(ident, pkg.TypesInfo) || len(ce.Args) != 2 {
					return true
				}
				keyLit, ok := ce.Args[0].(*ast.BasicLit)
				if !ok || keyLit.Kind != token.STRING || (keyLit.Value != `"err"` && keyLit.Value != `"error"`) {
					return true
				}
				inner, ok := ce.Args[1].(*ast.CallExpr)
				if !ok {
					return true
				}
				innerSel, ok := inner.Fun.(*ast.SelectorExpr)
				if ok && innerSel.Sel.Name == "Error" && len(inner.Args) == 0 {
					count++
				}
				return true
			})
		}
	}
	return count
}

// countLogChainCalls 检测 log.Log("name").XXX() 链式调用模式
// 这种模式绕过了 ctx 传递，应迁移为 log.L(ctx).XXX()
func countLogChainCalls(pkgs []*packages.Package) int {
	count := 0
	for _, pkg := range pkgs {
		if pkg.TypesInfo == nil {
			continue
		}
		for _, file := range pkg.Syntax {
			logAlias := getLogPkgAlias(file)
			ast.Inspect(file, func(n ast.Node) bool {
				ce, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				// 匹配 XXX.YYY(...) 形式，其中 XXX 是 log.Log(...) 调用
				sel, ok := ce.Fun.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				innerCall, ok := sel.X.(*ast.CallExpr)
				if !ok {
					return true
				}
				innerSel, ok := innerCall.Fun.(*ast.SelectorExpr)
				if !ok {
					return true
				}
				ident, ok := innerSel.X.(*ast.Ident)
				if !ok {
					return true
				}
				// 检查是否是 log.Log(...) 或 logger.Log(...)
				if ident.Name == logAlias && innerSel.Sel.Name == "Log" {
					pos := pkg.Fset.Position(ce.Pos())
					fmt.Printf("    %s:%d  %s.Log(...).%s(...)\n", pkg.Fset.Position(file.Pos()).Filename, pos.Line, logAlias, sel.Sel.Name)
					count++
				}
				return true
			})
		}
	}
	return count
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}
